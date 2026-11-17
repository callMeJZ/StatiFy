from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.data_processing.cells import MAX_ROWS, MAX_COLUMNS, validate_values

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
    columns: list[ManualColumnCreate] = Field(default_factory=list, max_length=MAX_COLUMNS)
    rows: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_ROWS)

    @field_validator("rows")
    @classmethod
    def valid_rows(cls, rows):
        for row in rows:
            validate_values(row)
        return rows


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

    @field_validator("values")
    @classmethod
    def valid_values(cls, values):
        return validate_values(values)


class RowUpdateRequest(BaseModel):
    values: dict[str, Any]

    @field_validator("values")
    @classmethod
    def valid_values(cls, values):
        return validate_values(values)
