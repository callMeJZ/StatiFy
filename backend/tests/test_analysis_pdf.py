import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select

from app.analysis import service as analysis
from app.auth.dependencies import get_current_user
from app.datasets import service as datasets
from app.db.session import get_db
from app.main import app
from app.models import DatasetRow, Report, User
from app.reports.pdf_builder import ReportAnalysisEntry, build_analysis_result_pdf


@pytest.fixture()
def saved_analyses(db_session, owner):
    pairs = [[-1,-1],[-1,1],[1,-1],[1,1]] * 2
    rows = [{"hours": a, "absences": b, "score": 10 + 2*a - 3*b + (1 if i < 4 else -1)} for i,(a,b) in enumerate(pairs)]
    dataset = datasets.create_dataset_from_table(db_session, owner, "Student study", "manual", list(rows[0]), rows, column_types={name:"numerical" for name in rows[0]})
    _, multiple = analysis.run_multiple_linear_regression(db_session, dataset, ["hours", "absences"], "score")
    _, one_sample = analysis.run_one_sample_ttest(db_session, dataset, "score", 0)
    return dataset, multiple, one_sample


@pytest.fixture()
def pdf_client(db_session, owner):
    def database():
        yield db_session
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_current_user] = lambda: owner
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def pdf_text(response):
    assert response.status_code == 200, response.text[:200] if response.status_code != 200 else ""
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "private, no-store"
    assert "attachment" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)


def test_download_contains_only_selected_analysis_and_does_not_create_reports(pdf_client, saved_analyses, db_session):
    dataset, multiple, one_sample = saved_analyses
    response = pdf_client.get(f"/api/datasets/{dataset.id}/analysis/results/{multiple.id}/pdf")
    text = pdf_text(response)
    pages = PdfReader(io.BytesIO(response.content)).pages
    assert len(pages) >= 2
    assert "Statistical Analysis Report" in pages[0].extract_text()
    assert "Selected Analysis" in pages[0].extract_text()
    assert "Key Insight & Interpretation" in pages[0].extract_text()
    assert "Correlation" in pages[0].extract_text() and "Residual" in pages[0].extract_text()
    assert "Correlation Plot: hours" in text and "Correlation Plot: absences" in text
    assert "Multiple Linear Regression" in text and "One-Sample t-Test" not in text
    assert "Residual Plot" in text
    assert "Detailed Calculations" in text and "Confidence interval calculation" in text
    assert str(multiple.id) in text and str(one_sample.id) not in text
    assert "Residual (actual - predicted)" in text and "8 complete observations" in text
    assert "Data Quality Summary" not in text and "Descriptive Statistics" not in text
    text = pdf_text(pdf_client.get(f"/api/datasets/{dataset.id}/analysis/results/{one_sample.id}/pdf"))
    assert "One-Sample t-Test" in text and "Multiple Linear Regression" not in text
    assert not db_session.scalars(select(Report)).all()


def test_old_results_request_rerun_instead_of_reconstructing_calculations(saved_analyses):
    dataset, multiple, _ = saved_analyses
    legacy = {key: value for key, value in multiple.result_payload.items() if key != "calculations"}
    entry = ReportAnalysisEntry(str(multiple.id), multiple.analysis_type, multiple.created_at, legacy)
    content = build_analysis_result_pdf(dataset.name, str(dataset.id), entry, multiple.created_at)
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)
    assert "Rerun the analysis to include a calculation worksheet" in text
    assert "Detailed Calculations" not in text
    assert "32.5000" in text


def test_historical_pdf_preserves_original_calculation(pdf_client, saved_analyses, db_session):
    dataset, multiple, _ = saved_analyses
    original = multiple.result_payload.copy()
    row = db_session.scalar(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id))
    row.values = {**row.values, "score": 999}
    db_session.commit()
    text = pdf_text(pdf_client.get(f"/api/datasets/{dataset.id}/analysis/results/{multiple.id}/pdf"))
    assert "Historical result" in text and "original saved calculation" in text
    assert "32.5000" in text and "999" not in text
    assert multiple.result_payload == original


def test_simple_regression_pdf_has_readable_formula_and_stored_plot(pdf_client, saved_analyses, db_session):
    dataset, _, _ = saved_analyses
    _, result = analysis.run_simple_linear_regression(db_session, dataset, "hours", "score")
    text = pdf_text(pdf_client.get(f"/api/datasets/{dataset.id}/analysis/results/{result.id}/pdf"))
    assert "Predicted Y =" in text and "Slope (beta1)" in text and "Intercept (beta0)" in text
    assert "Observed outcome (Y)" in text and "8 complete observations" in text
    assert "Sample size alone does not verify these assumptions." in " ".join(text.split())


def test_pdf_cannot_access_another_users_dataset(pdf_client, saved_analyses, db_session):
    dataset, result, _ = saved_analyses
    other = User(supabase_user_id="pdf-other-owner", email="other@example.com")
    db_session.add(other); db_session.commit()
    app.dependency_overrides[get_current_user] = lambda: other
    assert pdf_client.get(f"/api/datasets/{dataset.id}/analysis/results/{result.id}/pdf").status_code == 404


def test_pdf_cannot_mix_results_from_different_datasets(pdf_client, saved_analyses, db_session, owner):
    _, result, _ = saved_analyses
    other = datasets.create_dataset_from_table(db_session, owner, "Other", "manual", ["x"], [{"x":1}], column_types={"x":"numerical"})
    assert pdf_client.get(f"/api/datasets/{other.id}/analysis/results/{result.id}/pdf").status_code == 404
    assert pdf_client.get(f"/api/datasets/{other.id}/analysis/results/{uuid4()}/pdf").status_code == 404
