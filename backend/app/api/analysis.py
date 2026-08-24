from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analysis import service
from app.auth.authorization import get_owned_dataset
from app.db.session import get_db
from app.models import Dataset
from app.schemas.analysis import (
    AnalysisResultResponse,
    AnalysisValidationResponse,
    ChiSquareConditionsResponse,
    ChiSquareRequest,
    ChiSquareResultResponse,
    ContingencyTableResponse,
    CrossTabulationRequest,
    ValidateAnalysisRequest,
)

router = APIRouter(prefix="/datasets/{dataset_id}/analysis", tags=["analysis"])

DbSession = Annotated[Session, Depends(get_db)]
OwnedDataset = Annotated[Dataset, Depends(get_owned_dataset)]


@router.get("/recommendations", response_model=list[AnalysisValidationResponse])
def recommend_analyses(
    dataset_id: UUID,
    dataset: OwnedDataset,
    db: DbSession,
    variables: Annotated[list[str], Query(min_length=1, max_length=2, description="1 or 2 column names to get analysis recommendations for.")],
) -> list[AnalysisValidationResponse]:
    results = service.recommend_analyses(db, dataset, variables)
    return [AnalysisValidationResponse(**vars(r)) for r in results]


@router.post("/validate", response_model=AnalysisValidationResponse)
def validate_analysis(dataset_id: UUID, payload: ValidateAnalysisRequest, dataset: OwnedDataset, db: DbSession) -> AnalysisValidationResponse:
    result = service.validate_analysis(db, dataset, payload.analysis_type, payload.variables)
    return AnalysisValidationResponse(**vars(result))


@router.post("/cross-tabulation", response_model=ContingencyTableResponse)
def cross_tabulation(dataset_id: UUID, payload: CrossTabulationRequest, dataset: OwnedDataset, db: DbSession) -> ContingencyTableResponse:
    table = service.run_cross_tabulation(db, dataset, payload.row_variable, payload.column_variable)
    return ContingencyTableResponse(**vars(table))


@router.post("/chi-square", response_model=ChiSquareResultResponse, status_code=201)
def chi_square(dataset_id: UUID, payload: ChiSquareRequest, dataset: OwnedDataset, db: DbSession) -> ChiSquareResultResponse:
    result, analysis_result = service.run_chi_square(db, dataset, payload.row_variable, payload.column_variable, alpha=payload.alpha, force=payload.force)
    return ChiSquareResultResponse(
        analysis_result_id=analysis_result.id,
        row_variable=result.row_variable,
        column_variable=result.column_variable,
        contingency_table=ContingencyTableResponse(**analysis_result.result_payload["contingency_table"]),
        expected=result.expected,
        statistic=result.statistic,
        degrees_of_freedom=result.degrees_of_freedom,
        p_value=result.p_value,
        alpha=result.alpha,
        significant=result.significant,
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=ChiSquareConditionsResponse(**vars(result.conditions)),
    )


@router.get("/results", response_model=list[AnalysisResultResponse])
def list_analysis_results(dataset_id: UUID, dataset: OwnedDataset, db: DbSession) -> list[AnalysisResultResponse]:
    return service.list_analysis_results(db, dataset)


@router.get("/results/{result_id}", response_model=AnalysisResultResponse)
def get_analysis_result(dataset_id: UUID, result_id: UUID, dataset: OwnedDataset, db: DbSession) -> AnalysisResultResponse:
    return service.get_analysis_result(db, dataset, result_id)
