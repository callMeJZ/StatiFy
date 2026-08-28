import pytest
from fastapi.testclient import TestClient

from app.analysis import service as analysis_service
from app.auth.dependencies import get_current_user
from app.config import Settings, get_settings
from app.datasets import service as dataset_service
from app.db.session import get_db
from app.main import app


def _make_dataset_with_analysis(db_session, owner):
    rows = [{"gender": "A", "response": "Yes"}] * 10 + [{"gender": "A", "response": "No"}] * 20 + [{"gender": "B", "response": "Yes"}] * 20 + [{"gender": "B", "response": "No"}] * 10
    dataset = dataset_service.create_dataset_from_table(
        db_session, owner, "Survey", "manual", ["gender", "response", "age"], [{**r, "age": 25} for r in rows], column_types={"gender": "categorical", "response": "categorical", "age": "numerical"}
    )
    analysis_service.run_chi_square(db_session, dataset, "gender", "response")
    return dataset


@pytest.fixture()
def client(db_session, owner, tmp_path):
    def override_get_db():
        yield db_session

    def override_get_settings():
        return Settings(reports_dir=str(tmp_path))

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_settings] = override_get_settings
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_generate_report_endpoint(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/reports", json={})
    assert response.status_code == 201
    body = response.json()
    assert body["dataset_id"] == str(dataset.id)
    assert body["name"] == "Survey report"


def test_generate_report_endpoint_custom_name(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    response = client.post(f"/api/datasets/{dataset.id}/reports", json={"name": "Final Report"})
    assert response.status_code == 201
    assert response.json()["name"] == "Final Report"


def test_list_reports_endpoint(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    client.post(f"/api/datasets/{dataset.id}/reports", json={})
    response = client.get(f"/api/datasets/{dataset.id}/reports")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_report_endpoint(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    created = client.post(f"/api/datasets/{dataset.id}/reports", json={}).json()
    response = client.get(f"/api/datasets/{dataset.id}/reports/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_download_report_endpoint_returns_pdf_bytes(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    created = client.post(f"/api/datasets/{dataset.id}/reports", json={}).json()
    response = client.get(f"/api/datasets/{dataset.id}/reports/{created['id']}/download")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_delete_report_endpoint(client, db_session, owner):
    dataset = _make_dataset_with_analysis(db_session, owner)
    created = client.post(f"/api/datasets/{dataset.id}/reports", json={}).json()
    response = client.delete(f"/api/datasets/{dataset.id}/reports/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/api/datasets/{dataset.id}/reports/{created['id']}").status_code == 404


def test_report_routes_require_ownership(client, db_session):
    from app.models import User

    other = User(supabase_user_id="someone-else")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    other_dataset = dataset_service.create_dataset_from_table(db_session, other, "not yours", "manual", ["x"], [{"x": 1}])

    response = client.post(f"/api/datasets/{other_dataset.id}/reports", json={})
    assert response.status_code == 404
