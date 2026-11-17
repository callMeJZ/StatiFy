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


@pytest.mark.parametrize("force", [None, True, False])
def test_chi_square_endpoint_rejects_when_conditions_not_met(client, db_session, owner, force):
    rows = [{"a": "x", "b": "p"}] * 1 + [{"a": "x", "b": "q"}] * 1 + [{"a": "y", "b": "p"}] * 1 + [{"a": "y", "b": "q"}] * 20
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Small", "manual", ["a", "b"], rows, column_types={"a": "categorical", "b": "categorical"})
    request = {"row_variable": "a", "column_variable": "b"}
    if force is not None:
        request["force"] = force
    response = client.post(f"/api/datasets/{dataset.id}/analysis/chi-square", json=request)
    assert response.status_code == 422
    if force is None:
        assert "expected-frequency assumptions are not met" in response.json()["detail"]
        assert "Combine categories or collect more data" in response.json()["detail"]
    else:
        assert any(error["loc"][-1] == "force" and error["type"] == "extra_forbidden" for error in response.json()["detail"])
    assert client.get(f"/api/datasets/{dataset.id}/analysis/results").json() == []


@pytest.mark.parametrize("force", [True, False])
def test_chi_square_endpoint_rejects_force_option(client, db_session, owner, force):
    dataset = _make_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/chi-square",
        json={"row_variable": "gender", "column_variable": "response", "force": force},
    )
    assert response.status_code == 422
    assert any(error["loc"][-1] == "force" and error["type"] == "extra_forbidden" for error in response.json()["detail"])
    assert client.get(f"/api/datasets/{dataset.id}/analysis/results").json() == []


def test_analysis_routes_require_ownership(client, db_session):
    from app.models import User

    other = User(supabase_user_id="someone-else")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    other_dataset = dataset_service.create_dataset_from_table(db_session, other, "not yours", "manual", ["x", "y"], [{"x": 1, "y": 2}])

    response = client.get(f"/api/datasets/{other_dataset.id}/analysis/recommendations", params={"variables": ["x"]})
    assert response.status_code == 404


# ---- New inferential analysis endpoint tests ----

def _make_numeric_dataset(db_session, owner):
    """A dataset with numerical columns suitable for t-tests and regression."""
    rows = [
        {"score": 10, "pre": 10, "post": 15, "group": "A"},
        {"score": 12, "pre": 12, "post": 17, "group": "A"},
        {"score": 14, "pre": 14, "post": 19, "group": "A"},
        {"score": 16, "pre": 16, "post": 21, "group": "A"},
        {"score": 18, "pre": 18, "post": 23, "group": "A"},
        {"score": 30, "pre": 20, "post": 22, "group": "B"},
        {"score": 32, "pre": 22, "post": 24, "group": "B"},
        {"score": 34, "pre": 24, "post": 26, "group": "B"},
        {"score": 36, "pre": 26, "post": 28, "group": "B"},
        {"score": 38, "pre": 28, "post": 30, "group": "B"},
    ]
    return dataset_service.create_dataset_from_table(
        db_session, owner, "Scores", "manual",
        ["score", "pre", "post", "group"], rows,
        column_types={"score": "numerical", "pre": "numerical", "post": "numerical", "group": "categorical"},
    )


def _make_anova_dataset(db_session, owner):
    """A dataset with 3 groups for ANOVA."""
    rows = (
        [{"value": v, "group": "A"} for v in [1, 2, 3, 4, 5]]
        + [{"value": v, "group": "B"} for v in [4, 5, 6, 7, 8]]
        + [{"value": v, "group": "C"} for v in [7, 8, 9, 10, 11]]
    )
    return dataset_service.create_dataset_from_table(
        db_session, owner, "ANOVA", "manual",
        ["value", "group"], rows,
        column_types={"value": "numerical", "group": "categorical"},
    )


def test_one_sample_ttest_endpoint(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/one-sample-ttest",
        json={"variable": "score", "reference_value": 5},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert "analysis_result_id" in body
    assert body["n"] == 10


def test_one_sample_ttest_rejects_categorical(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/one-sample-ttest",
        json={"variable": "group", "reference_value": 0},
    )
    assert response.status_code == 422


def test_independent_ttest_endpoint(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/independent-ttest",
        json={"numerical_variable": "score", "grouping_variable": "group"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert body["variant"] in ("Student's t-test", "Welch's t-test")
    assert len(body["group_labels"]) == 2


def test_paired_ttest_endpoint(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/paired-ttest",
        json={"variable1": "pre", "variable2": "post"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert body["n_pairs"] == 10


def test_one_way_anova_endpoint(client, db_session, owner):
    dataset = _make_anova_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/one-way-anova",
        json={"numerical_variable": "value", "grouping_variable": "group"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert body["k_groups"] == 3
    assert body["df_between"] == 2
    assert body["post_hoc"] is not None
    assert len(body["post_hoc"]) == 3


def test_one_way_anova_rejects_two_groups(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/one-way-anova",
        json={"numerical_variable": "score", "grouping_variable": "group"},
    )
    assert response.status_code == 422
    assert "2 groups" in response.json()["detail"]


def test_simple_linear_regression_endpoint(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/simple-linear-regression",
        json={"predictor": "pre", "outcome": "post"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["significant"] is True
    assert body["r_squared"] > 0.5
    assert "Ŷ =" in body["equation"]
    assert body["fitted_line"]["x_min"] <= body["fitted_line"]["x_max"]


def test_regression_rejects_categorical_predictor(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    response = client.post(
        f"/api/datasets/{dataset.id}/analysis/simple-linear-regression",
        json={"predictor": "group", "outcome": "score"},
    )
    assert response.status_code == 422


def test_new_analysis_results_persisted(client, db_session, owner):
    dataset = _make_numeric_dataset(db_session, owner)
    # Run one sample t-test
    client.post(
        f"/api/datasets/{dataset.id}/analysis/one-sample-ttest",
        json={"variable": "score", "reference_value": 0},
    )
    # Run independent t-test
    client.post(
        f"/api/datasets/{dataset.id}/analysis/independent-ttest",
        json={"numerical_variable": "score", "grouping_variable": "group"},
    )
    results = client.get(f"/api/datasets/{dataset.id}/analysis/results")
    assert results.status_code == 200
    types = {r["analysis_type"] for r in results.json()}
    assert "one_sample_ttest" in types
    assert "independent_ttest" in types
