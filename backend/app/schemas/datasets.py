from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

VariableTypeLiteral = Literal["categorical", "ordinal", "numerical"]


class DatasetColumnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    position: int
    variable_type: VariableTypeLiteral | None


class DatasetListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    source_type: str
    row_count: int
    column_count: int
    created_at: datetime
    updated_at: datetime


class DatasetDetailResponse(DatasetListItem):
    columns: list[DatasetColumnResponse]


class DatasetRowResponse(BaseModel):
    id: UUID
    row_number: int
    values: dict[str, Any]


class DatasetPreviewResponse(BaseModel):
    dataset_id: UUID
    total_rows: int
    limit: int
    offset: int
    columns: list[DatasetColumnResponse]
    rows: list[DatasetRowResponse]


class ColumnSummaryResponse(BaseModel):
    name: str
    variable_type: VariableTypeLiteral | None
    total_count: int
    missing_count: int
    invalid_count: int
    unique_count: int


class DatasetSummaryResponse(BaseModel):
    dataset_id: UUID
    row_count: int
    column_count: int
    has_missing_values: bool
    has_invalid_values: bool
    columns: list[ColumnSummaryResponse]


class ManualColumnCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    variable_type: VariableTypeLiteral | None = None


class ManualDatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    columns: list[ManualColumnCreate] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)


class DatasetRenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ColumnCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    variable_type: VariableTypeLiteral | None = None


class ColumnUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    variable_type: VariableTypeLiteral | None = None


class RowCreateRequest(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class RowUpdateRequest(BaseModel):
    values: dict[str, Any]
