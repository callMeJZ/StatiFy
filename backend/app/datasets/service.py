from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.data_processing.type_detection import VariableType, detect_column_types
from app.data_processing.validation import DatasetSummary, summarize_dataset
from app.models import Dataset, DatasetColumn, DatasetRow, User, Report
from app.data_processing.cells import validate_values, validate_dimensions
from app.datasets.snapshot import lock_dataset


def _clean_row(column_names: list[str], values: dict[str, Any]) -> dict[str, Any]:
    unknown = set(values) - set(column_names)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    try:
        validate_values(values)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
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
    try:
        validate_dimensions(len(rows), len(column_names))
        if not name.strip() or len(name) > 255 or any(not c.strip() or len(c) > 255 for c in column_names):
            raise ValueError('Dataset and column names must contain 1 to 255 characters.')
        if len(set(column_names)) != len(column_names):
            raise ValueError('Column names must be unique.')
        for row in rows:
            validate_values(row)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    detected_types = detect_column_types(column_names, rows)
    if column_types:
        detected_types.update(column_types)
    dataset = Dataset(owner_id=owner.id, name=name, source_type=source_type, row_count=len(rows), column_count=len(column_names))
    dataset.columns = [DatasetColumn(name=col_name, position=position, variable_type=detected_types.get(col_name)) for position, col_name in enumerate(column_names)]
    dataset.rows = [DatasetRow(row_number=row_number, values=_clean_row(column_names, row)) for row_number, row in enumerate(rows, start=1)]
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def list_datasets(db: Session, owner: User, limit: int = 50, offset: int = 0) -> list[Dataset]:
    return list(db.scalars(select(Dataset).where(Dataset.owner_id == owner.id).order_by(Dataset.created_at.desc(), Dataset.id).limit(limit).offset(offset)))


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
    lock_dataset(db, dataset)
    dataset.name = name
    db.commit()
    db.refresh(dataset)
    return dataset


def delete_dataset(db: Session, dataset: Dataset) -> None:
    lock_dataset(db, dataset)
    from app.reports.service import delete_with_report_files
    reports = list(db.scalars(select(Report).where(Report.dataset_id == dataset.id)))
    delete_with_report_files(db, lambda: db.delete(dataset), reports)


def add_column(db: Session, dataset: Dataset, name: str, variable_type: VariableType | None) -> DatasetColumn:
    lock_dataset(db, dataset)
    _check_dimensions(dataset.row_count, dataset.column_count + 1)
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
    lock_dataset(db, dataset)
    db.refresh(column)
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
    lock_dataset(db, dataset)
    db.refresh(column)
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
    lock_dataset(db, dataset)
    column_names = [c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))]
    _check_dimensions(dataset.row_count + 1, dataset.column_count)
    next_row_number = (db.scalar(select(func.coalesce(func.max(DatasetRow.row_number), 0)).where(DatasetRow.dataset_id == dataset.id))) + 1
    row = DatasetRow(dataset_id=dataset.id, row_number=next_row_number, values=_clean_row(column_names, values))
    db.add(row)
    dataset.row_count += 1
    db.commit()
    db.refresh(row)
    return row


def update_row(db: Session, dataset: Dataset, row: DatasetRow, values: dict[str, Any]) -> DatasetRow:
    lock_dataset(db, dataset)
    column_names = [c.name for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))]
    unknown = set(values) - set(column_names)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    _clean_row(column_names, values)
    db.refresh(row)
    row.values = {**row.values, **values}
    db.commit()
    db.refresh(row)
    return row


def remove_row(db: Session, dataset: Dataset, row: DatasetRow) -> None:
    lock_dataset(db, dataset)
    db.delete(row)
    dataset.row_count = max(dataset.row_count - 1, 0)
    db.commit()


def _check_dimensions(rows: int, columns: int) -> None:
    try:
        validate_dimensions(rows, columns)
    except ValueError as exc:
        raise HTTPException(413, str(exc)) from None
