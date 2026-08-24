import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.datasets import service as dataset_service
from app.db.session import get_db
from app.main import app


def _make_dataset(db_session, owner):
    rows = [{"gender": "A", "response": "Yes"}] * 10 + [{"gender": "A", "response": "No"}] * 20 + [{"gender": "B", "response": "Yes"}] * 20 + [{"gender": "B", "response": "No"}] * 10
    return dataset_service.create_dataset_from_table(
        db_session, owner, "Survey", "manual", ["gender", "response", "age"], [{**r, "age": 25} for r in rows], column_types={"gender": "categorical", "response": "categorical", "age": "numerical"}
    )


@pytest.fixture()
def client(db_session, owner):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: owner
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_recommendations_endpoint(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.get(f"/api/datasets/{dataset.id}/analysis/recommendations", params={"variables": ["gender", "response"]})
    assert response.status_code == 200
    body = response.json()
    allowed = {r["analysis_type"] for r in body if r["allowed"]}
    assert "chi_square_test_of_independence" in allowed


def test_validate_endpoint_matches_spec_rejection_example(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/analysis/validate", json={"analysis_type": "mean", "variables": ["gender"]})
    assert response.status_code == 200
    body = response.json()
    assert body["allowed"] is False
    assert body["reason"] == "Mean is not appropriate for this categorical variable. Consider frequency or percentage analysis."


def test_cross_tabulation_endpoint(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/analysis/cross-tabulation", json={"row_variable": "gender", "column_variable": "response"})
    assert response.status_code == 200
    body = response.json()
    assert body["grand_total"] == 60
    assert body["row_labels"] == ["A", "B"]


def test_cross_tabulation_endpoint_rejects_numerical_variable(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/analysis/cross-tabulation", json={"row_variable": "gender", "column_variable": "age"})
    assert response.status_code == 422


def test_chi_square_endpoint_returns_full_result_and_persists(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/analysis/chi-square", json={"row_variable": "gender", "column_variable": "response"})
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert body["degrees_of_freedom"] == 1
    assert "causes" not in body["interpretation"]
    assert body["conditions"]["met"] is True

    results_response = client.get(f"/api/datasets/{dataset.id}/analysis/results")
    assert results_response.status_code == 200
    assert len(results_response.json()) == 1

    single = client.get(f"/api/datasets/{dataset.id}/analysis/results/{body['analysis_result_id']}")
    assert single.status_code == 200
    assert single.json()["analysis_type"] == "chi_square_test_of_independence"


def test_chi_square_endpoint_rejects_when_conditions_not_met(client, db_session, owner):
    rows = [{"a": "x", "b": "p"}] * 1 + [{"a": "x", "b": "q"}] * 1 + [{"a": "y", "b": "p"}] * 1 + [{"a": "y", "b": "q"}] * 20
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Small", "manual", ["a", "b"], rows, column_types={"a": "categorical", "b": "categorical"})
    response = client.post(f"/api/datasets/{dataset.id}/analysis/chi-square", json={"row_variable": "a", "column_variable": "b"})
    assert response.status_code == 422


def test_chi_square_endpoint_force_overrides_rejection(client, db_session, owner):
    rows = [{"a": "x", "b": "p"}] * 1 + [{"a": "x", "b": "q"}] * 1 + [{"a": "y", "b": "p"}] * 1 + [{"a": "y", "b": "q"}] * 20
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Small", "manual", ["a", "b"], rows, column_types={"a": "categorical", "b": "categorical"})
    response = client.post(f"/api/datasets/{dataset.id}/analysis/chi-square", json={"row_variable": "a", "column_variable": "b", "force": True})
    assert response.status_code == 201
    assert response.json()["conditions"]["met"] is False


def test_analysis_routes_require_ownership(client, db_session):
    from app.models import User

    other = User(supabase_user_id="someone-else")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    other_dataset = dataset_service.create_dataset_from_table(db_session, other, "not yours", "manual", ["x", "y"], [{"x": 1, "y": 2}])

    response = client.get(f"/api/datasets/{other_dataset.id}/analysis/recommendations", params={"variables": ["x"]})
    assert response.status_code == 404
