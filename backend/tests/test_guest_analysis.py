import json

from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app


def upload(client: TestClient, path: str, csv_data: str, options: dict | None = None):
    return client.post(
        f"/api/guest/{path}",
        files={"file": ("study.csv", csv_data.encode(), "text/csv")},
        data={"options": json.dumps(options)} if options is not None else {},
    )


def test_guest_preview_is_temporary_and_classification_changes_quality():
    def forbid_persistent_database():
        raise AssertionError("Guest analysis must not open the configured database")

    app.dependency_overrides[get_db] = forbid_persistent_database
    try:
        with TestClient(app) as client:
            response = upload(client, "preview", "group,score\nA,12\nB,missing\n", {"column_types": {"score": "numerical"}})
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 200
    result = response.json()
    assert result["row_count"] == 2
    assert result["columns"][1]["variable_type"] == "numerical"
    assert result["summary"]["has_invalid_values"] is True
    assert result["rows"][0]["values"]["group"] == "A"


def test_guest_recommendations_and_descriptive_use_existing_engine():
    csv_data = "group,score\nA,10\nA,12\nB,20\nB,22\n"
    with TestClient(app) as client:
        recommended = upload(client, "recommendations", csv_data, {"variables": ["score", "group"]})
        descriptive = upload(client, "analyze", csv_data, {"method": "descriptive"})
    assert recommended.status_code == 200
    assert any(item["analysis_type"] == "independent_ttest" and item["allowed"] for item in recommended.json())
    assert descriptive.status_code == 200
    assert descriptive.json()["data"][1]["mean"] == 16.0


def test_guest_inferential_result_is_not_saved_to_project_database():
    csv_data = "group,score\n" + "".join(f"A,{10 + i}\nB,{20 + i}\n" for i in range(10))
    options = {"method": "independent_ttest", "selections": {"numerical_variable": "score", "grouping_variable": "group"}}
    with TestClient(app) as client:
        response = upload(client, "analyze", csv_data, options)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["group_labels"] == ["A", "B"]
    assert data["p_value"] < 0.05
    assert data["conditions"]["sample_sizes_adequate"] is True


def test_guest_chi_square_rejects_sparse_data_without_result():
    csv_data = "group,outcome\nA,yes\nA,no\nB,yes\nB,no\n"
    options = {"method": "chi_square_test_of_independence", "selections": {"row_variable": "group", "column_variable": "outcome"}}
    with TestClient(app) as client:
        response = upload(client, "analyze", csv_data, options)
    assert response.status_code == 422
    assert "expected-frequency assumptions" in response.json()["detail"]


def test_guest_rejects_large_files_and_unknown_columns():
    with TestClient(app) as client:
        large = client.post("/api/guest/preview", files={"file": ("study.csv", b"x" * 2_000_001, "text/csv")})
        unknown = upload(client, "preview", "value\n1\n", {"column_types": {"other": "numerical"}})
    assert large.status_code == 413
    assert unknown.status_code == 400
