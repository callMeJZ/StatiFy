from collections.abc import Generator
import json

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


database_url = get_settings().database_url
# Bound connection attempts so an unavailable remote database cannot leave
# sign-in waiting on the database driver's default network timeout.
connect_args = {"connect_timeout": 3} if make_url(database_url).get_backend_name() == "postgresql" else {}
engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args, json_serializer=lambda value: json.dumps(value, allow_nan=False))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

