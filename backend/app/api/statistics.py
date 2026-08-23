from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.authorization import get_owned_dataset
from app.db.session import get_db
from app.models import Dataset
from app.schemas.statistics import DescriptiveStatisticsResponse
from app.statistics import service

router = APIRouter(prefix="/datasets", tags=["statistics"])

DbSession = Annotated[Session, Depends(get_db)]
OwnedDataset = Annotated[Dataset, Depends(get_owned_dataset)]


@router.get("/{dataset_id}/statistics/descriptive", response_model=list[DescriptiveStatisticsResponse])
def get_descriptive_statistics(
    dataset_id: UUID,
    dataset: OwnedDataset,
    db: DbSession,
    columns: Annotated[list[str] | None, Query(description="Limit to these column names; omit for all columns.")] = None,
    sample: Annotated[bool, Query(description="Use the sample (n-1) formula for variance/standard deviation. False uses the population (n) formula.")] = True,
) -> list[DescriptiveStatisticsResponse]:
    results = service.compute_dataset_descriptive_statistics(db, dataset, column_names=columns, sample=sample)
    return [DescriptiveStatisticsResponse(**vars(r)) for r in results]
