from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.auth.authorization import get_owned_column, get_owned_dataset, get_owned_row
from app.auth.dependencies import get_current_user
from app.data_processing.parsing import DatasetParseError, parse_upload
from app.datasets import service
from app.data_processing.cells import MAX_FILE_BYTES
from starlette.concurrency import run_in_threadpool
from app.db.session import get_db
from app.models import Dataset, DatasetColumn, DatasetRow, User
from app.schemas.datasets import (
    ColumnCreateRequest,
    ColumnSummaryResponse,
    ColumnUpdateRequest,
    DatasetColumnResponse,
    DatasetDetailResponse,
    DatasetListItem,
    DatasetPreviewResponse,
    DatasetRenameRequest,
    DatasetRowResponse,
    DatasetSummaryResponse,
    ManualDatasetCreate,
    RowCreateRequest,
    RowUpdateRequest,
)

router = APIRouter(prefix="/datasets", tags=["datasets"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
OwnedDataset = Annotated[Dataset, Depends(get_owned_dataset)]
OwnedColumn = Annotated[DatasetColumn, Depends(get_owned_column)]
OwnedRow = Annotated[DatasetRow, Depends(get_owned_row)]


@router.post("/import", response_model=DatasetDetailResponse, status_code=status.HTTP_201_CREATED)
async def import_dataset(db: DbSession, current_user: CurrentUser, file: Annotated[UploadFile, File()], name: Annotated[str | None, Form()] = None) -> Dataset:
    if file.filename is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A file is required.")
    file_bytes = await file.read(MAX_FILE_BYTES + 1)
    if len(file_bytes) > MAX_FILE_BYTES:
        raise HTTPException(413, 'Files must be 25 MB or smaller.')
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is empty.")
    try:
        table, source_type = await run_in_threadpool(parse_upload, file.filename, file_bytes)
    except DatasetParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    dataset_name = name or file.filename
    dataset = await run_in_threadpool(service.create_dataset_from_table, db, current_user, dataset_name, source_type, table.column_names, table.rows)
    return await run_in_threadpool(service.get_dataset_with_columns, db, dataset)


@router.post("/manual", response_model=DatasetDetailResponse, status_code=status.HTTP_201_CREATED)
def create_manual_dataset(payload: ManualDatasetCreate, db: DbSession, current_user: CurrentUser) -> Dataset:
    column_names = [c.name for c in payload.columns]
    if len(set(column_names)) != len(column_names):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Column names must be unique.")
    column_types = {c.name: c.variable_type for c in payload.columns if c.variable_type is not None}
    dataset = service.create_dataset_from_table(db, current_user, payload.name, "manual", column_names, payload.rows, column_types=column_types or None)
    return service.get_dataset_with_columns(db, dataset)


@router.get("", response_model=list[DatasetListItem])
def list_datasets(db: DbSession, current_user: CurrentUser, limit: Annotated[int, Query(ge=1, le=200)] = 50, offset: Annotated[int, Query(ge=0)] = 0) -> list[Dataset]:
    return service.list_datasets(db, current_user, limit=limit, offset=offset)


@router.get("/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset(dataset_id: UUID, dataset: OwnedDataset, db: DbSession) -> Dataset:
    return service.get_dataset_with_columns(db, dataset)


@router.patch("/{dataset_id}", response_model=DatasetDetailResponse)
def rename_dataset(dataset_id: UUID, payload: DatasetRenameRequest, dataset: OwnedDataset, db: DbSession) -> Dataset:
    service.rename_dataset(db, dataset, payload.name)
    return service.get_dataset_with_columns(db, dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: UUID, dataset: OwnedDataset, db: DbSession) -> None:
    service.delete_dataset(db, dataset)


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def preview_dataset(dataset_id: UUID, dataset: OwnedDataset, db: DbSession, limit: Annotated[int, Query(ge=1, le=500)] = 50, offset: Annotated[int, Query(ge=0)] = 0) -> DatasetPreviewResponse:
    detailed = service.get_dataset_with_columns(db, dataset)
    total, rows = service.get_dataset_preview(db, dataset, limit, offset)
    return DatasetPreviewResponse(
        dataset_id=dataset.id,
        total_rows=total,
        limit=limit,
        offset=offset,
        columns=[DatasetColumnResponse.model_validate(c) for c in detailed.columns],
        rows=[DatasetRowResponse(id=r.id, row_number=r.row_number, values=r.values) for r in rows],
    )


@router.get("/{dataset_id}/summary", response_model=DatasetSummaryResponse)
def summarize_dataset(dataset_id: UUID, dataset: OwnedDataset, db: DbSession) -> DatasetSummaryResponse:
    summary = service.get_dataset_summary(db, dataset)
    return DatasetSummaryResponse(
        dataset_id=dataset.id,
        row_count=summary.row_count,
        column_count=summary.column_count,
        has_missing_values=summary.has_missing_values,
        has_invalid_values=summary.has_invalid_values,
        columns=[ColumnSummaryResponse(name=c.name, variable_type=c.variable_type, total_count=c.total_count, missing_count=c.missing_count, invalid_count=c.invalid_count, unique_count=c.unique_count) for c in summary.columns],
    )


@router.post("/{dataset_id}/columns", response_model=DatasetColumnResponse, status_code=status.HTTP_201_CREATED)
def add_column(dataset_id: UUID, payload: ColumnCreateRequest, dataset: OwnedDataset, db: DbSession) -> DatasetColumn:
    return service.add_column(db, dataset, payload.name, payload.variable_type)


@router.patch("/{dataset_id}/columns/{column_id}", response_model=DatasetColumnResponse)
def update_column(dataset_id: UUID, column_id: UUID, payload: ColumnUpdateRequest, dataset: OwnedDataset, column: OwnedColumn, db: DbSession) -> DatasetColumn:
    return service.update_column(db, dataset, column, payload.name, payload.variable_type)


@router.delete("/{dataset_id}/columns/{column_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_column(dataset_id: UUID, column_id: UUID, dataset: OwnedDataset, column: OwnedColumn, db: DbSession) -> None:
    service.remove_column(db, dataset, column)


@router.post("/{dataset_id}/rows", response_model=DatasetRowResponse, status_code=status.HTTP_201_CREATED)
def add_row(dataset_id: UUID, payload: RowCreateRequest, dataset: OwnedDataset, db: DbSession) -> DatasetRow:
    return service.add_row(db, dataset, payload.values)


@router.patch("/{dataset_id}/rows/{row_id}", response_model=DatasetRowResponse)
def update_row(dataset_id: UUID, row_id: UUID, payload: RowUpdateRequest, dataset: OwnedDataset, row: OwnedRow, db: DbSession) -> DatasetRow:
    return service.update_row(db, dataset, row, payload.values)


@router.delete("/{dataset_id}/rows/{row_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_row(dataset_id: UUID, row_id: UUID, dataset: OwnedDataset, row: OwnedRow, db: DbSession) -> None:
    service.remove_row(db, dataset, row)
