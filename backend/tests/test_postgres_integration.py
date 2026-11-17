"""Real migration/JSONB/locking checks against an explicitly disposable local DB.

Set STATIFY_TEST_POSTGRES_URL to localhost/.../statify_test. Never uses the
application's DATABASE_URL and refuses hosted databases and non-test names.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.models import User, Dataset, DatasetRow
from app.datasets import service as datasets
from app.analysis import service as analysis
from app.reports import service as reports
from app.config import get_settings

URL = os.getenv("STATIFY_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="STATIFY_TEST_POSTGRES_URL is not configured; real PostgreSQL checks were not run")


@pytest.fixture(scope="module")
def pg_engine():
    parsed = make_url(URL)
    assert parsed.host in {"localhost", "127.0.0.1", "postgres"}
    assert parsed.database == "statify_test", "Only the disposable statify_test database is allowed"
    engine = create_engine(URL)
    with engine.begin() as connection:
        for role in ("anon", "authenticated"):
            connection.execute(text(f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') THEN CREATE ROLE {role}; END IF; END $$"))
    env = {**os.environ, "DATABASE_URL":URL, "SUPABASE_URL":"https://example.supabase.co"}
    subprocess.run([sys.executable,"-m","alembic","upgrade","head"], cwd=Path(__file__).resolve().parents[1], env=env, check=True)
    yield engine
    engine.dispose()


@pytest.fixture
def pg_data(pg_engine):
    with Session(pg_engine, expire_on_commit=False, autoflush=False) as db:
        owner = User(supabase_user_id=str(uuid4())); db.add(owner); db.commit()
        dataset = datasets.create_dataset_from_table(db, owner, "PG integration", "manual", ["x","y"], [{"x":1,"y":2},{"x":2,"y":4},{"x":3,"y":6}], {"x":"numerical","y":"numerical"})
        yield db, dataset
        db.rollback(); db.delete(owner); db.commit()


def test_migration_restricts_all_data_api_tables(pg_engine):
    with pg_engine.connect() as connection:
        rows = connection.execute(text("SELECT relname, relrowsecurity, has_table_privilege('anon', c.oid, 'SELECT'), has_table_privilege('authenticated', c.oid, 'SELECT') FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND relname IN ('users','datasets','dataset_rows','dataset_columns','analysis_results','reports')" )).all()
        assert len(rows) == 6
        assert all(rls and not anon and not authenticated for _,rls,anon,authenticated in rows)


def test_real_jsonb_persistence_and_durable_pdf(pg_data, tmp_path, monkeypatch):
    db,dataset = pg_data
    result,saved = analysis.run_simple_linear_regression(db,dataset,"x","y")
    db.expire(saved)
    assert saved.result_payload["f_statistic"] is None
    assert saved.result_payload["inference_available"] is False
    monkeypatch.setattr(get_settings(),"report_storage","database")
    report = reports.generate_report(db,dataset,tmp_path)
    db.expire(report)
    assert report.content.startswith(b"%PDF") and report.storage_path is None


def test_parent_lock_serializes_concurrent_row_numbers(pg_engine, pg_data):
    db,dataset = pg_data
    dataset_id=dataset.id
    def add(value):
        with Session(pg_engine,expire_on_commit=False,autoflush=False) as worker:
            target=worker.get(Dataset,dataset_id)
            datasets.add_row(worker,target,{"x":value,"y":value*2})
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(add,[4,5]))
    db.refresh(dataset)
    rows=db.scalars(select(DatasetRow).where(DatasetRow.dataset_id==dataset_id)).all()
    assert dataset.row_count == len(rows) == 5
    assert sorted(r.row_number for r in rows) == [1,2,3,4,5]
