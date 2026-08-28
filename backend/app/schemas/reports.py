from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GenerateReportRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    analysis_result_ids: list[UUID] | None = Field(default=None, description="Include only these persisted analysis results. Omit to include all analysis results for the dataset.")


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_id: UUID
    name: str
    created_at: datetime
