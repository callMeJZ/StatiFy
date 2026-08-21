import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.main import app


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


def test_import_csv_creates_dataset(client):
    files = {"file": ("survey.csv", b"gender,age\nM,30\nF,25\n", "text/csv")}
    response = client.post("/api/datasets/import", files=files)
    assert response.status_code == 201
    body = response.json()
    assert body["row_count"] == 2
    assert body["column_count"] == 2
    assert {c["name"] for c in body["columns"]} == {"gender", "age"}


def test_import_rejects_unsupported_file_type(client):
    files = {"file": ("notes.txt", b"hello", "text/plain")}
    response = client.post("/api/datasets/import", files=files)
    assert response.status_code == 400


def test_import_rejects_empty_file(client):
    files = {"file": ("survey.csv", b"", "text/csv")}
    response = client.post("/api/datasets/import", files=files)
    assert response.status_code == 400


def test_create_manual_dataset(client):
    payload = {
        "name": "Manual Entry",
        "columns": [{"name": "satisfaction", "variable_type": "ordinal"}],
        "rows": [{"satisfaction": "High"}, {"satisfaction": "Low"}],
    }
    response = client.post("/api/datasets/manual", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["source_type"] == "manual"
    assert body["columns"][0]["variable_type"] == "ordinal"


def test_create_manual_dataset_rejects_duplicate_column_names(client):
    payload = {"name": "Bad", "columns": [{"name": "x"}, {"name": "x"}], "rows": []}
    response = client.post("/api/datasets/manual", json=payload)
    assert response.status_code == 400


def _create_dataset(client) -> str:
    payload = {"name": "d", "columns": [{"name": "age", "variable_type": "numerical"}], "rows": [{"age": 30}, {"age": None}]}
    return client.post("/api/datasets/manual", json=payload).json()["id"]


def test_list_datasets_returns_created_dataset(client):
    dataset_id = _create_dataset(client)
    response = client.get("/api/datasets")
    assert response.status_code == 200
    assert any(d["id"] == dataset_id for d in response.json())


def test_get_dataset_preview(client):
    dataset_id = _create_dataset(client)
    response = client.get(f"/api/datasets/{dataset_id}/preview")
    assert response.status_code == 200
    body = response.json()
    assert body["total_rows"] == 2
    assert len(body["rows"]) == 2


def test_get_dataset_summary_reports_missing_values(client):
    dataset_id = _create_dataset(client)
    response = client.get(f"/api/datasets/{dataset_id}/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["has_missing_values"] is True
    assert body["columns"][0]["missing_count"] == 1


def test_rename_dataset(client):
    dataset_id = _create_dataset(client)
    response = client.patch(f"/api/datasets/{dataset_id}", json={"name": "Renamed"})
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"


def test_add_and_remove_column(client):
    dataset_id = _create_dataset(client)
    add_response = client.post(f"/api/datasets/{dataset_id}/columns", json={"name": "notes"})
    assert add_response.status_code == 201
    column_id = add_response.json()["id"]

    delete_response = client.delete(f"/api/datasets/{dataset_id}/columns/{column_id}")
    assert delete_response.status_code == 204


def test_add_update_and_remove_row(client):
    dataset_id = _create_dataset(client)
    add_response = client.post(f"/api/datasets/{dataset_id}/rows", json={"values": {"age": 40}})
    assert add_response.status_code == 201
    row_id = add_response.json()["id"]

    update_response = client.patch(f"/api/datasets/{dataset_id}/rows/{row_id}", json={"values": {"age": 41}})
    assert update_response.status_code == 200
    assert update_response.json()["values"]["age"] == 41

    delete_response = client.delete(f"/api/datasets/{dataset_id}/rows/{row_id}")
    assert delete_response.status_code == 204


def test_dataset_not_found_for_other_owner(client, db_session):
    from app.models import User

    other = User(supabase_user_id="other-user")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)

    from app.datasets import service

    other_dataset = service.create_dataset_from_table(db_session, other, "not-yours", "manual", ["x"], [{"x": 1}])
    response = client.get(f"/api/datasets/{other_dataset.id}")
    assert response.status_code == 404


def test_delete_dataset(client):
    dataset_id = _create_dataset(client)
    response = client.delete(f"/api/datasets/{dataset_id}")
    assert response.status_code == 204
    assert client.get(f"/api/datasets/{dataset_id}").status_code == 404
