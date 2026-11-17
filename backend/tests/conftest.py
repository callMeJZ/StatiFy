import os

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_JWKS_URL", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
os.environ.setdefault("SUPABASE_JWT_ISSUER", "https://example.supabase.co/auth/v1")
os.environ.setdefault("REPORT_STORAGE", "filesystem")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import User  # noqa: F401 -- ensures all ORM models are registered on Base.metadata


@pytest.fixture()
def db_session():
    # StaticPool keeps a single shared connection alive for the whole engine, which is
    # required for an in-memory SQLite database: without it, TestClient's requests (which
    # run in a worker thread) would open a *new*, empty in-memory database per connection.
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def owner(db_session):
    user = User(supabase_user_id="test-subject", email="researcher@example.com")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user

