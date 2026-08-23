from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dataset, DatasetColumn, DatasetRow
from app.statistics.descriptive import DescriptiveStatistics, compute_descriptive_statistics


def _get_columns(db: Session, dataset: Dataset, column_names: list[str] | None) -> list[DatasetColumn]:
    query = select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id).order_by(DatasetColumn.position)
    columns = list(db.scalars(query))
    if column_names is None:
        return columns
    by_name = {c.name: c for c in columns}
    unknown = set(column_names) - set(by_name)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    return [by_name[name] for name in column_names]


def compute_dataset_descriptive_statistics(
    db: Session,
    dataset: Dataset,
    column_names: list[str] | None = None,
    sample: bool = True,
) -> list[DescriptiveStatistics]:
    columns = _get_columns(db, dataset, column_names)
    rows = list(db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)))
    row_values = [row.values for row in rows]
    return [compute_descriptive_statistics(column.name, column.variable_type, [values.get(column.name) for values in row_values], sample=sample) for column in columns]
