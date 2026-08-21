from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.models import Dataset, DatasetColumn, DatasetRow, User


def get_owned_dataset(dataset_id: UUID, current_user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]) -> Dataset:
    dataset = db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.owner_id == current_user.id))
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return dataset


def get_owned_column(column_id: UUID, dataset: Annotated[Dataset, Depends(get_owned_dataset)], db: Annotated[Session, Depends(get_db)]) -> DatasetColumn:
    column = db.scalar(select(DatasetColumn).where(DatasetColumn.id == column_id, DatasetColumn.dataset_id == dataset.id))
    if column is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Column not found")
    return column


def get_owned_row(row_id: UUID, dataset: Annotated[Dataset, Depends(get_owned_dataset)], db: Annotated[Session, Depends(get_db)]) -> DatasetRow:
    row = db.scalar(select(DatasetRow).where(DatasetRow.id == row_id, DatasetRow.dataset_id == dataset.id))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Row not found")
    return row

