from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.data_processing.type_detection import VariableType, detect_column_types
from app.data_processing.validation import DatasetSummary, summarize_dataset
from app.models import Dataset, DatasetColumn, DatasetRow, User


def _clean_row(column_names: list[str], values: dict[str, Any]) -> dict[str, Any]:
    unknown = set(values) - set(column_names)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    return {name: values.get(name) for name in column_names}


def create_dataset_from_table(
    db: Session,
    owner: User,
    name: str,
    source_type: str,
    column_names: list[str],
    rows: list[dict[str, Any]],
    column_types: dict[str, VariableType] | None = None,
) -> Dataset:
    detected_types = column_types or detect_column_types(column_names, rows)
    dataset = Dataset(owner_id=owner.id, name=name, source_type=source_type, row_count=len(rows), column_count=len(column_names))
    dataset.columns = [DatasetColumn(name=col_name, position=position, variable_type=detected_types.get(col_name)) for position, col_name in enumerate(column_names)]
    dataset.rows = [DatasetRow(row_number=row_number, values=_clean_row(column_names, row)) for row_number, row in enumerate(rows, start=1)]
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def list_datasets(db: Session, owner: User) -> list[Dataset]:
    return list(db.scalars(select(Dataset).where(Dataset.owner_id == owner.id).order_by(Dataset.created_at.desc())))


def get_dataset_with_columns(db: Session, dataset: Dataset) -> Dataset:
    # populate_existing forces SQLAlchemy to refresh an already-loaded `columns` collection
    # (expire_on_commit=False means it otherwise wouldn't notice rows added/removed elsewhere
    # in this same session, e.g. right after add_column/remove_column).
    return db.scalar(select(Dataset).options(selectinload(Dataset.columns)).where(Dataset.id == dataset.id).execution_options(populate_existing=True))


def get_dataset_preview(db: Session, dataset: Dataset, limit: int, offset: int) -> tuple[int, list[DatasetRow]]:
    total = db.scalar(select(func.count()).select_from(DatasetRow).where(DatasetRow.dataset_id == dataset.id)) or 0
    rows = list(db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id).order_by(DatasetRow.row_number).limit(limit).offset(offset)))
    return total, rows


def get_dataset_summary(db: Session, dataset: Dataset) -> DatasetSummary:
    columns = list(db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id).order_by(DatasetColumn.position)))
    rows = list(db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)))
    row_values = [row.values for row in rows]
    return summarize_dataset([(c.name, c.variable_type) for c in columns], row_values)


def rename_dataset(db: Session, dataset: Dataset, name: str) -> Dataset:
    dataset.name = name
    db.commit()
    db.refresh(dataset)
    return dataset


def delete_dataset(db: Session, dataset: Dataset) -> None:
    db.delete(dataset)
    db.commit()


def add_column(db: Session, dataset: Dataset, name: str, variable_type: VariableType | None) -> DatasetColumn:
    existing_names = {c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))}
    if name in existing_names:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Column '{name}' already exists.")
    next_position = db.scalar(select(func.coalesce(func.max(DatasetColumn.position), -1)).where(DatasetColumn.dataset_id == dataset.id)) + 1
    column = DatasetColumn(dataset_id=dataset.id, name=name, position=next_position, variable_type=variable_type)
    db.add(column)
    for row in db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)):
        row.values = {**row.values, name: None}
    dataset.column_count += 1
    db.commit()
    db.refresh(column)
    return column


def update_column(db: Session, dataset: Dataset, column: DatasetColumn, name: str | None, variable_type: VariableType | None) -> DatasetColumn:
    if name is not None and name != column.name:
        existing_names = {c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id, DatasetColumn.id != column.id))}
        if name in existing_names:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Column '{name}' already exists.")
        old_name = column.name
        column.name = name
        for row in db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)):
            values = dict(row.values)
            values[name] = values.pop(old_name, None)
            row.values = values
    if variable_type is not None:
        column.variable_type = variable_type
    db.commit()
    db.refresh(column)
    return column


def remove_column(db: Session, dataset: Dataset, column: DatasetColumn) -> None:
    removed_name = column.name
    db.delete(column)
    db.flush()  # session autoflush is off; flush explicitly so the position query below excludes this column
    for row in db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)):
        values = dict(row.values)
        values.pop(removed_name, None)
        row.values = values
    dataset.column_count = max(dataset.column_count - 1, 0)
    remaining = list(db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id).order_by(DatasetColumn.position)))
    for position, remaining_column in enumerate(remaining):
        remaining_column.position = position
    db.commit()


def add_row(db: Session, dataset: Dataset, values: dict[str, Any]) -> DatasetRow:
    column_names = [c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))]
    next_row_number = (db.scalar(select(func.coalesce(func.max(DatasetRow.row_number), 0)).where(DatasetRow.dataset_id == dataset.id))) + 1
    row = DatasetRow(dataset_id=dataset.id, row_number=next_row_number, values=_clean_row(column_names, values))
    db.add(row)
    dataset.row_count += 1
    db.commit()
    db.refresh(row)
    return row


def update_row(db: Session, dataset: Dataset, row: DatasetRow, values: dict[str, Any]) -> DatasetRow:
    column_names = [c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))]
    unknown = set(values) - set(column_names)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    row.values = {**row.values, **values}
    db.commit()
    db.refresh(row)
    return row


def remove_row(db: Session, dataset: Dataset, row: DatasetRow) -> None:
    db.delete(row)
    dataset.row_count = max(dataset.row_count - 1, 0)
    db.commit()
