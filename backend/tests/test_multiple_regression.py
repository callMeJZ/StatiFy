from dataclasses import asdict
from datetime import datetime, timezone
import io
import json
import math

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
import numpy as np

from app.analysis.multiple_regression import compute_multiple_linear_regression
from app.analysis.regression import RegressionError
from app.analysis.registry import validate_compatibility
from app.auth.dependencies import get_current_user
from app.datasets import service as datasets
from app.db.session import get_db
from app.main import app
from app.models import AnalysisResult
from app.reports.pdf_builder import ReportAnalysisEntry, build_report_pdf
from app.statistics.service import compute_dataset_descriptive_statistics


def observations():
    x = [[-1, -1], [-1, 1], [1, -1], [1, 1]] * 2
    y = [10 + 2 * a - 3 * b + (1 if i < 4 else -1) for i, (a, b) in enumerate(x)]
    return x, y


def test_known_orthogonal_model_and_inference():
    x, y = observations()
    result = compute_multiple_linear_regression(["hours", "absences"], "score", x, y)
    assert [c["estimate"] for c in result.coefficients] == pytest.approx([10, 2, -3])
    assert result.r_squared == pytest.approx(13 / 14)
    assert result.adjusted_r_squared == pytest.approx(.9)
    assert result.f_statistic == pytest.approx(32.5)
    assert result.f_p_value == pytest.approx((1 / 14) ** 2.5)
    assert result.degrees_of_freedom == 5
    for coefficient in result.coefficients:
        assert coefficient["standard_error"] == pytest.approx(math.sqrt(.2))
        assert coefficient["confidence_interval"][1] - coefficient["estimate"] == pytest.approx(2.5705818356 * math.sqrt(.2))
    assert [c["vif"] for c in result.coefficients[1:]] == pytest.approx([1, 1])
    assert result.inference_available and result.significant
    assert result.observed_x == x and result.observed_y == y
    assert [item["pearson_r"] for item in result.predictor_correlations] == pytest.approx([2 / math.sqrt(14), -3 / math.sqrt(14)])
    assert [item["slope"] for item in result.predictor_correlations] == pytest.approx([2, -3])
    assert [item["intercept"] for item in result.predictor_correlations] == pytest.approx([10, 10])
    json.dumps(asdict(result), allow_nan=False)
    c = result.calculations
    assert c["sst"] == pytest.approx(112)
    assert c["ssr"] == pytest.approx(104)
    assert c["sse"] == pytest.approx(8)
    assert c["mse"] == pytest.approx(1.6)
    assert c["msr"] == pytest.approx(52)
    assert c["two_predictor"]["determinant"] == pytest.approx(64)
    assert c["two_predictor"]["numerators"] == pytest.approx([128, -192])
    assert sum(row["residual_squared"] for row in c["appendix_rows"]) == pytest.approx(c["sse"])
    assert sum(c["ssr_components"]) == pytest.approx(c["ssr"])
    assert c["worked_prediction"]["predicted_y"] == pytest.approx(result.fitted_y[0])


def test_predictor_units_do_not_change_model_fit():
    x, y = observations()
    result = compute_multiple_linear_regression(["big", "small"], "score", [[a * 1e9, b * 1e-9] for a, b in x], y)
    assert [c["estimate"] for c in result.coefficients] == pytest.approx([10, 2e-9, -3e9])
    assert result.f_statistic == pytest.approx(32.5)


def test_plot_samples_stay_aligned_and_correlations_use_all_rows():
    rng = np.random.default_rng(12)
    x = rng.normal(size=(650, 2))
    y = 3 + x @ [2, -4] + rng.normal(size=650)
    result = compute_multiple_linear_regression(["a", "b"], "y", x.tolist(), y.tolist())
    shown = np.linspace(0, 649, 500, dtype=int)
    assert result.observed_x == x[shown].tolist()
    assert result.observed_y == y[shown].tolist()
    assert len(result.residuals) == len(result.fitted_y) == 500
    assert len(result.calculations["appendix_rows"]) == 100
    assert result.calculations["sums"] == pytest.approx(np.column_stack((x, y)).sum(axis=0))
    design = np.column_stack((np.ones(650), x))
    independent_beta = np.linalg.lstsq(design, y, rcond=None)[0]
    assert result.calculations["sse"] == pytest.approx(np.sum((y - design @ independent_beta) ** 2))
    for index, trend in enumerate(result.predictor_correlations):
        assert trend["pearson_r"] == pytest.approx(np.corrcoef(x[:, index], y)[0, 1])
        slope, intercept = np.polyfit(x[:, index], y, 1)
        assert trend["slope"] == pytest.approx(slope)
        assert trend["intercept"] == pytest.approx(intercept)


@pytest.mark.parametrize("x,y,message", [
    ([[1, 1], [2, 2], [3, 3], [4, 4]], [1, 2, 4, 5], "redundant"),
    ([[1, 2], [1, 4], [1, 3], [1, 5]], [1, 2, 4, 5], "zero variance"),
    ([[1, 2], [2, 4], [3, 3]], [1, 2, 4], "at least 4"),
    ([[1, 2], [2, 4], [3, 3], [4, 5]], [1, 1, 1, 1], "outcome has zero variance"),
    ([[1, 2], [2, 4], [3, 3], [4, float("inf")]], [1, 2, 4, 5], "finite"),
])
def test_invalid_models_are_rejected(x, y, message):
    with pytest.raises(RegressionError, match=message):
        compute_multiple_linear_regression(["x1", "x2"], "y", x, y)


def test_exact_fit_has_no_invented_inference():
    x, _ = observations()
    result = compute_multiple_linear_regression(["a", "b"], "y", x, [10 + 2*a - 3*b for a,b in x])
    assert result.r_squared == pytest.approx(1)
    assert not result.inference_available
    assert result.f_statistic is None and result.f_p_value is None
    assert all(c["p_value"] is None and c["confidence_interval"] == [] for c in result.coefficients)
    assert result.calculations["t_critical"] is None
    assert result.calculations["covariance_diagonal"] == [None] * 3


def test_reference_simulated_42_student_worksheet():
    # Values from the user's instructional PDF appendix, not measured student data.
    x = [[.9,0],[1.2,2],[1.5,0],[1.7,3],[2,1],[2.2,3],[1,3],[1.9,4],
         [1.3,2],[1.6,4],[2.1,2],[1.1,1],[1.8,2],[1.4,1],[2,0],[.9,3],
         [1.7,4],[1.5,3],[3.4,5],[3.7,7],[4,5],[4.2,8],[4.5,6],[4.7,8],
         [3.5,8],[4.4,9],[3.8,7],[4.1,9],[4.6,7],[3.6,6],[4.3,7],[3.9,6],
         [4.5,5],[3.4,8],[4.2,9],[5.6,9],[7.4,12],[7.7,14],[8,12],[8.2,15],
         [8.5,13],[8.7,15]]
    result = compute_multiple_linear_regression(["hours", "exercises"], "score", x, [50]*18+[83]*17+[124]+[165]*6)
    c = result.calculations
    assert c["sums"] == pytest.approx([150.7,248,3425])
    assert [c["raw_cross_products"][i][i] for i in range(3)] == pytest.approx([751.81,2174,340839])
    assert c["raw_cross_products"][0][1:] == pytest.approx([1254,15797.3])
    assert c["raw_cross_products"][1][2] == pytest.approx(26341)
    assert c["two_predictor"]["determinant"] == pytest.approx(17182.3043,abs=.0001)
    assert [item["estimate"] for item in result.coefficients] == pytest.approx([22.1445,15.2370,.8013],abs=.0001)
    assert [c["sst"],c["ssr"],c["sse"]] == pytest.approx([61538.4048,58354.0726,3184.3322],abs=.0001)
    assert result.f_statistic == pytest.approx(357.3448,abs=.0001)
    assert result.coefficients[1]["vif"] == pytest.approx(8.7176,abs=.0001)
    assert len(c["appendix_rows"]) == 42


def test_multiple_regression_recommendations_require_numerical_variables():
    assert validate_compatibility("multiple_linear_regression", ["numerical"] * 3).allowed
    assert validate_compatibility("multiple_linear_regression", ["numerical"] * 11).allowed
    assert not validate_compatibility("multiple_linear_regression", ["numerical"] * 12).allowed
    assert not validate_compatibility("multiple_linear_regression", ["numerical", "numerical", "categorical"]).allowed


def test_ten_predictors_and_collinearity_warning():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(120, 10))
    y = 3 + x @ np.arange(1, 11) + rng.normal(size=120)
    result = compute_multiple_linear_regression([f"x{i}" for i in range(10)], "y", x.tolist(), y.tolist())
    assert len(result.coefficients) == 11 and result.degrees_of_freedom == 109
    overlapping = np.column_stack((x[:,0], x[:,0] + .01*x[:,1]))
    result = compute_multiple_linear_regression(["a", "b"], "y", overlapping.tolist(), y.tolist())
    assert result.coefficients[1]["vif"] > 5
    assert any("VIF" in warning for warning in result.conditions["additional_warnings"])


def test_endpoint_saved_results_missing_rows_and_pdf(db_session, owner):
    x, y = observations()
    rows = [{"hours": a, "absences": b, "score": score} for (a,b),score in zip(x,y)]
    rows += [{"hours": None, "absences": 1, "score": 9}, {"hours": 2, "absences": "bad", "score": 12}]
    dataset = datasets.create_dataset_from_table(db_session, owner, "Multiple regression QA", "manual", ["hours", "absences", "score"], rows, column_types={name:"numerical" for name in rows[0]})
    def session():
        yield db_session
    app.dependency_overrides[get_db] = session
    app.dependency_overrides[get_current_user] = lambda: owner
    try:
        with TestClient(app) as client:
            url = f"/api/datasets/{dataset.id}/analysis"
            recommended = client.get(url + "/recommendations", params={"variables":["hours","absences","score"]})
            assert recommended.status_code == 200
            assert any(item["analysis_type"] == "multiple_linear_regression" and item["allowed"] for item in recommended.json())
            response = client.post(url + "/multiple-linear-regression", json={"predictors":["hours","absences"],"outcome":"score"})
            assert response.status_code == 201, response.text
            payload = response.json()
            assert payload["excluded_rows"] == 2 and payload["n"] == 8
            assert payload["coefficients"][1]["estimate"] == pytest.approx(2)
            assert payload["observed_x"] == x
            assert len(payload["predictor_correlations"]) == 2
            assert payload["calculations"]["sst"] == pytest.approx(112)
            saved = client.get(url + "/results").json()[0]
            assert saved["analysis_type"] == "multiple_linear_regression" and not saved["is_stale"]
            assert saved["result_payload"]["coefficients"] == payload["coefficients"]
            assert saved["result_payload"]["predictor_correlations"] == payload["predictor_correlations"]
            assert saved["result_payload"]["calculations"] == payload["calculations"]
            for invalid in (["hours","hours"], ["hours","score"], ["hours"], ["hours","unknown"]):
                assert client.post(url + "/multiple-linear-regression", json={"predictors":invalid,"outcome":"score"}).status_code in (400,422)
            assert db_session.query(AnalysisResult).count() == 1
    finally:
        app.dependency_overrides.clear()
    entry = ReportAnalysisEntry(saved["id"], saved["analysis_type"], datetime.now(timezone.utc), saved["result_payload"])
    pdf = build_report_pdf(dataset_name=dataset.name, dataset_id=str(dataset.id), source_type="manual", row_count=10, column_count=3, generated_at=datetime.now(timezone.utc), quality_summary=datasets.get_dataset_summary(db_session, dataset), descriptive_stats=compute_dataset_descriptive_statistics(db_session, dataset), analysis_results=[entry])
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    assert "Multiple Linear Regression" in text and "hours" in text and "Confidence interval" in text
    assert "Detailed Calculations" in text and "Corrected sums" in text and "Worked prediction" in text
    cover = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert "Correlation" in cover and "Residual" in cover
    assert "Correlation Plot: hours" in text and "Correlation Plot: absences" in text


def test_guest_multiple_regression():
    x, y = observations()
    csv = "hours,absences,score\n" + "\n".join(f"{a},{b},{score}" for (a,b),score in zip(x,y))
    with TestClient(app) as client:
        options = {"method":"multiple_linear_regression", "column_types":{"hours":"numerical","absences":"numerical","score":"numerical"}, "selections":{"outcome":"score","predictors":["hours","absences"]}}
        response = client.post("/api/guest/analyze", files={"file":("qa.csv",csv,"text/csv")}, data={"options":json.dumps(options)})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["f_statistic"] == pytest.approx(32.5)
    assert response.json()["data"]["observed_x"] == x
    assert response.json()["data"]["predictor_correlations"][1]["pearson_r"] < 0
