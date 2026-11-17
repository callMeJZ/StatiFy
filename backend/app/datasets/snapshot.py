"""Content identity shared by analyses and reports, without changing table layout."""
import hashlib
import json
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Dataset, DatasetColumn, DatasetRow


def lock_dataset(db: Session, dataset: Dataset) -> None:
    # All edits and calculations take the same parent lock. PostgreSQL holds it
    # until commit/rollback; SQLite ignores FOR UPDATE in isolated tests.
    db.scalar(select(Dataset).where(Dataset.id == dataset.id).with_for_update().execution_options(populate_existing=True))


def dataset_fingerprint(db: Session, dataset: Dataset) -> str:
    columns = db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id).order_by(DatasetColumn.position, DatasetColumn.id))
    rows = db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id).order_by(DatasetRow.row_number, DatasetRow.id))
    digest = hashlib.sha256()
    digest.update(json.dumps([{"name": c.name, "type": c.variable_type} for c in columns], sort_keys=True, allow_nan=False).encode())
    for row in rows:
        digest.update(b"\n")
        digest.update(json.dumps(row.values, sort_keys=True, allow_nan=False).encode())
    return digest.hexdigest()
