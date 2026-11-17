import io
import json
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pypdf import PdfReader
from sqlalchemy import select
from app.main import app
from app.db.session import get_db
from app.auth.dependencies import get_current_user
from app.data_processing.parsing import parse_csv, parse_excel, DatasetParseError
from app.data_processing.type_detection import is_numeric_value
from app.datasets import service as datasets
from app.datasets.snapshot import dataset_fingerprint
from app.analysis import service as analysis
from app.analysis.t_test import _levene_test
from app.analysis.anova import _levene_test_groups, compute_one_way_anova, AnovaError
from app.models import AnalysisResult, Report, User
from app.reports import service as reports
from app.config import get_settings


@pytest.fixture
def client(db_session, owner):
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user] = lambda: owner
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("data", [b"x,y\n1,2,3\n", b"x,y\n1\n", b'x,y\n"unterminated,2\n'])
def test_csv_rejects_shifted_or_malformed_records(data):
    with pytest.raises(DatasetParseError):
        parse_csv(data)


def test_csv_quotes_and_multiline_values_are_preserved():
    table = parse_csv(b'x,y\n"a,b",2\n"two\nlines",3\n')
    assert table.rows == [{"x":"a,b","y":2},{"x":"two\nlines","y":3}]


def test_excel_header_and_values_use_first_sheet():
    workbook = Workbook()
    workbook.active.append(["a","b"]); workbook.active.append([1,2])
    second = workbook.create_sheet(); second.append(["c","d"]); second.append([3,4])
    workbook.active = 1
    stream = io.BytesIO(); workbook.save(stream)
    assert parse_excel(stream.getvalue()).rows == [{"a":1,"b":2}]
    with pytest.raises(DatasetParseError, match="expands"):
        parse_excel(stream.getvalue(), max_expanded_bytes=10)


def test_parser_limits_run_before_dataframe_loading():
    with patch("app.data_processing.parsing.pd.read_csv") as reader:
        with pytest.raises(DatasetParseError, match="Dataset limits"):
            parse_csv(b"x\n1\n2\n", max_rows=1)
        reader.assert_not_called()


@pytest.mark.parametrize("value", [float("inf"), float("nan"), "inf", "-Infinity", "NaN"])
def test_nonfinite_values_are_not_numeric(value):
    assert is_numeric_value(value) is False


@pytest.mark.parametrize("data", [b"x\ninf\n", b"x\nNaN\n", b"x\n1e999\n"])
def test_nonfinite_uploads_are_rejected(data):
    with pytest.raises(DatasetParseError, match="finite"):
        parse_csv(data)


@pytest.mark.parametrize("value", [{"nested":1}, [1,2], "Infinity"])
def test_manual_creation_rejects_unsupported_cells(client, value):
    response = client.post("/api/datasets/manual", json={"name":"Invalid", "columns":[{"name":"x"}], "rows":[{"x":value}]})
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["independent-ttest", "one-way-anova"])
def test_execution_rejects_swapped_named_roles(client, db_session, owner, method):
    dataset = datasets.create_dataset_from_table(db_session, owner, "Roles", "manual", ["score","group"], [{"score":1,"group":"10"},{"score":1,"group":"20"},{"score":2,"group":"10"},{"score":2,"group":"20"}], {"score":"numerical","group":"categorical"})
    response = client.post(f"/api/datasets/{dataset.id}/analysis/{method}", json={"numerical_variable":"group","grouping_variable":"score"})
    assert response.status_code == 422
    assert not analysis.list_analysis_results(db_session, dataset)


def test_perfect_fit_has_explicit_strict_json_safe_inference(client, db_session, owner):
    dataset = datasets.create_dataset_from_table(db_session, owner, "Exact", "manual", ["x","y"], [{"x":1,"y":2},{"x":2,"y":4},{"x":3,"y":6}], {"x":"numerical","y":"numerical"})
    response = client.post(f"/api/datasets/{dataset.id}/analysis/simple-linear-regression", json={"predictor":"x","outcome":"y"})
    assert response.status_code == 201
    result = response.json()
    assert result["inference_available"] is False
    assert result["f_statistic"] is None and result["f_p_value"] is None
    assert result["slope"] == 2
    payload = analysis.list_analysis_results(db_session, dataset)[0].result_payload
    json.dumps(payload, allow_nan=False)


def test_levene_degenerate_cases_never_claim_verified_equal_variance():
    unequal = _levene_test([0,2], [0,20])
    assert unequal.equal_variances is False and unequal.p_value == 0
    assert unequal.f_statistic is None
    unknown = _levene_test([0,2], [10,12])
    assert unknown.equal_variances is False and unknown.p_value is None
    assert _levene_test_groups({"a":[0,2],"b":[0,20],"c":[0,200]}).equal_variances is False


def test_anova_rejects_unequal_variances():
    with pytest.raises(AnovaError, match="Equal variances"):
        compute_one_way_anova("score", "group", {"a":list(range(35)), "b":[1,2,3], "c":[4,5,6]})


def sample(db, owner):
    return datasets.create_dataset_from_table(db, owner, "Snapshot", "manual", ["score"], [{"score":1},{"score":2},{"score":3}], {"score":"numerical"})


def test_reports_exclude_stale_analyses_and_identify_version(db_session, owner, tmp_path):
    dataset = sample(db_session, owner)
    _, result = analysis.run_one_sample_ttest(db_session, dataset, "score", 0)
    assert analysis.list_analysis_results(db_session, dataset)[0].is_stale is False
    datasets.add_row(db_session, dataset, {"score":100})
    assert analysis.list_analysis_results(db_session, dataset)[0].is_stale is True
    report = reports.generate_report(db_session, dataset, tmp_path)
    text = "\n".join(page.extract_text() for page in PdfReader(report.storage_path).pages)
    assert "26.5" in text and "One-Sample t-Test" not in text
    assert "Data version:" in text and "excluded" in text
    with pytest.raises(HTTPException) as error:
        reports.generate_report(db_session, dataset, tmp_path, analysis_result_ids=[result.id])
    assert error.value.status_code == 422


def test_legacy_results_have_unknown_revision(db_session, owner):
    dataset = sample(db_session, owner)
    db_session.add(AnalysisResult(dataset_id=dataset.id, analysis_type="legacy", result_payload={}))
    db_session.commit()
    assert analysis.list_analysis_results(db_session, dataset)[0].is_stale is True


def test_report_limits_disclose_omitted_records(db_session, owner, tmp_path):
    dataset = sample(db_session, owner)
    db_session.add_all([AnalysisResult(dataset_id=dataset.id, analysis_type="legacy", result_payload={}) for _ in range(101)])
    db_session.commit()
    report = reports.generate_report(db_session, dataset, tmp_path)
    text = "\n".join(page.extract_text() for page in PdfReader(report.storage_path).pages)
    assert "Only the latest 100 saved analyses" in text and "1 older result(s) omitted" in text


@pytest.mark.parametrize("change", ["row", "type", "column_name", "add_column", "remove_column"])
def test_fingerprint_changes_for_relevant_edits(db_session, owner, change):
    dataset = sample(db_session, owner); before = dataset_fingerprint(db_session, dataset)
    column = datasets.get_dataset_with_columns(db_session, dataset).columns[0]
    if change == "row": datasets.update_row(db_session, dataset, dataset.rows[0], {"score":8})
    elif change == "type": datasets.update_column(db_session, dataset, column, None, "categorical")
    elif change == "column_name": datasets.update_column(db_session, dataset, column, "renamed", None)
    elif change == "add_column": datasets.add_column(db_session, dataset, "extra", None)
    else: datasets.remove_column(db_session, dataset, column)
    assert dataset_fingerprint(db_session, dataset) != before


def test_markup_labels_generate_literal_pdf_text(db_session, owner, tmp_path):
    name = "score <b> & value"
    dataset = datasets.create_dataset_from_table(db_session, owner, "PDF <b>", "manual", [name], [{name:1},{name:2},{name:3}], {name:"numerical"})
    analysis.run_one_sample_ttest(db_session, dataset, name, 0)
    report = reports.generate_report(db_session, dataset, tmp_path)
    text = "\n".join(page.extract_text() for page in PdfReader(report.storage_path).pages)
    assert name in text


def test_dataset_deletion_removes_pdf_files(db_session, owner, tmp_path):
    dataset = sample(db_session, owner); report = reports.generate_report(db_session, dataset, tmp_path)
    path = Path(report.storage_path); assert path.exists()
    datasets.delete_dataset(db_session, dataset)
    assert not path.exists()
    assert db_session.scalar(select(Report).where(Report.id == report.id)) is None


def test_failed_report_commit_cleans_new_file(db_session, owner, tmp_path, monkeypatch):
    dataset = sample(db_session, owner)
    monkeypatch.setattr(db_session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("commit failed")))
    with pytest.raises(RuntimeError, match="commit failed"):
        reports.generate_report(db_session, dataset, tmp_path)
    assert not list(tmp_path.iterdir())


def test_failed_delete_restores_legacy_file(db_session, owner, tmp_path, monkeypatch):
    dataset = sample(db_session, owner)
    report = reports.generate_report(db_session, dataset, tmp_path)
    path = Path(report.storage_path)
    monkeypatch.setattr(db_session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("delete failed")))
    with pytest.raises(RuntimeError, match="delete failed"):
        reports.delete_report(db_session, dataset, report)
    assert path.exists() and list(tmp_path.iterdir()) == [path]


def test_database_reports_download_without_local_file(client, db_session, owner, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "report_storage", "database")
    dataset = sample(db_session, owner); report = reports.generate_report(db_session, dataset, tmp_path)
    assert report.storage_path is None and report.content.startswith(b"%PDF")
    response = client.get(f"/api/datasets/{dataset.id}/reports/{report.id}/download")
    assert response.status_code == 200 and response.content == report.content
    assert not list(tmp_path.iterdir())


def test_dashboard_aggregates_are_owner_scoped(client, db_session, owner, tmp_path):
    dataset = sample(db_session, owner); analysis.run_one_sample_ttest(db_session, dataset, "score", 0)
    reports.generate_report(db_session, dataset, tmp_path)
    other = User(supabase_user_id="other-audit-owner"); db_session.add(other); db_session.commit()
    foreign = sample(db_session, other); analysis.run_one_sample_ttest(db_session, foreign, "score", 0)
    response = client.get("/api/dashboard")
    assert response.json() == {"dataset_count":1,"row_count":3,"analysis_count":1,"report_count":1,"analysis_usage":{"one_sample_ttest":1}}


def test_list_pagination_keeps_ownership(client, db_session, owner):
    for _ in range(3): sample(db_session, owner)
    first = client.get("/api/datasets?limit=2").json()
    last = client.get("/api/datasets?limit=2&offset=2").json()
    assert len(first) == 2 and len(last) == 1
    assert len({row["id"] for row in first + last}) == 3
