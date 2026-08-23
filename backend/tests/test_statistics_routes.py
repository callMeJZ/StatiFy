import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.datasets import service as dataset_service
from app.db.session import get_db
from app.main import app
from app.statistics import service as stats_service


def _make_dataset(db_session, owner):
    return dataset_service.create_dataset_from_table(
        db_session,
        owner,
        "Survey",
        "manual",
        ["gender", "age"],
        [{"gender": "M", "age": 30}, {"gender": "F", "age": 25}, {"gender": "M", "age": None}],
        column_types={"gender": "categorical", "age": "numerical"},
    )


def test_compute_dataset_descriptive_statistics_returns_all_columns(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    results = stats_service.compute_dataset_descriptive_statistics(db_session, dataset)
    by_column = {r.column: r for r in results}
    assert set(by_column) == {"gender", "age"}
    assert by_column["gender"].mean is None
    assert by_column["age"].mean == pytest.approx(27.5)
    assert by_column["age"].missing_count == 1


def test_compute_dataset_descriptive_statistics_filters_by_column(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    results = stats_service.compute_dataset_descriptive_statistics(db_session, dataset, column_names=["age"])
    assert [r.column for r in results] == ["age"]


def test_compute_dataset_descriptive_statistics_rejects_unknown_column(db_session, owner):
    from fastapi import HTTPException

    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException):
        stats_service.compute_dataset_descriptive_statistics(db_session, dataset, column_names=["nonexistent"])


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


def test_descriptive_statistics_route_returns_all_columns(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.get(f"/api/datasets/{dataset.id}/statistics/descriptive")
    assert response.status_code == 200
    body = response.json()
    assert {row["column"] for row in body} == {"gender", "age"}
    age_row = next(row for row in body if row["column"] == "age")
    assert age_row["mean"] == pytest.approx(27.5)
    assert age_row["variance_type"] == "sample"


def test_descriptive_statistics_route_filters_columns(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.get(f"/api/datasets/{dataset.id}/statistics/descriptive", params={"columns": ["age"]})
    assert response.status_code == 200
    body = response.json()
    assert [row["column"] for row in body] == ["age"]


def test_descriptive_statistics_route_population_variance(client, db_session, owner):
    dataset = dataset_service.create_dataset_from_table(
        db_session, owner, "Scores", "manual", ["score"], [{"score": v} for v in [2, 4, 4, 4, 5, 5, 7, 9]], column_types={"score": "numerical"}
    )
    response = client.get(f"/api/datasets/{dataset.id}/statistics/descriptive", params={"sample": False})
    assert response.status_code == 200
    body = response.json()
    assert body[0]["variance"] == pytest.approx(4.0)
    assert body[0]["variance_type"] == "population"


def test_descriptive_statistics_route_rejects_unknown_column(client, db_session, owner):
    dataset = _make_dataset(db_session, owner)
    response = client.get(f"/api/datasets/{dataset.id}/statistics/descriptive", params={"columns": ["nope"]})
    assert response.status_code == 400


def test_descriptive_statistics_route_requires_ownership(client, db_session):
    from app.models import User

    other = User(supabase_user_id="someone-else")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    other_dataset = dataset_service.create_dataset_from_table(db_session, other, "not yours", "manual", ["x"], [{"x": 1}])

    response = client.get(f"/api/datasets/{other_dataset.id}/statistics/descriptive")
    assert response.status_code == 404
