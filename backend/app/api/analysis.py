from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.analysis import service
from app.auth.authorization import get_owned_dataset
from app.db.session import get_db
from app.models import Dataset
from app.reports import service as report_service
from app.schemas.analysis import (
    AnalysisResultResponse,
    AnalysisValidationResponse,
    AnovaConditionsResponse,
    AnovaLeveneResponse,
    ChiSquareConditionsResponse,
    ChiSquareRequest,
    ChiSquareResultResponse,
    ContingencyTableResponse,
    CrossTabulationRequest,
    FittedLineResponse,
    GroupSummaryResponse,
    IndependentTTestConditionsResponse,
    IndependentTTestRequest,
    IndependentTTestResponse,
    LeveneResultResponse,
    OneSampleTTestRequest,
    OneSampleTTestResponse,
    OneWayAnovaRequest,
    OneWayAnovaResponse,
    PairedTTestConditionsResponse,
    PairedTTestRequest,
    PairedTTestResponse,
    PostHocComparisonResponse,
    RegressionConditionsResponse,
    SimpleLinearRegressionRequest,
    SimpleLinearRegressionResponse,
    MultipleLinearRegressionRequest,
    MultipleLinearRegressionResponse,
    TTestConditionsResponse,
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
    variables: Annotated[list[str], Query(min_length=1, max_length=11, description="1–11 column names to get analysis recommendations for.")],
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
    result, analysis_result = service.run_chi_square(db, dataset, payload.row_variable, payload.column_variable, alpha=payload.alpha)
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


# ---------------------------------------------------------------------------
# T-tests
# ---------------------------------------------------------------------------

@router.post("/one-sample-ttest", response_model=OneSampleTTestResponse, status_code=201)
def one_sample_ttest(dataset_id: UUID, payload: OneSampleTTestRequest, dataset: OwnedDataset, db: DbSession) -> OneSampleTTestResponse:
    result, ar = service.run_one_sample_ttest(db, dataset, payload.variable, payload.reference_value, alpha=payload.alpha)
    return OneSampleTTestResponse(
        analysis_result_id=ar.id,
        variable=result.variable,
        n=result.n,
        mean=result.mean,
        reference_value=result.reference_value,
        mean_difference=result.mean_difference,
        standard_error=result.standard_error,
        t_statistic=result.t_statistic,
        degrees_of_freedom=result.degrees_of_freedom,
        p_value=result.p_value,
        alpha=result.alpha,
        significant=result.significant,
        confidence_interval=list(result.confidence_interval),
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=TTestConditionsResponse(**asdict(result.conditions)),
    )


@router.post("/independent-ttest", response_model=IndependentTTestResponse, status_code=201)
def independent_ttest(dataset_id: UUID, payload: IndependentTTestRequest, dataset: OwnedDataset, db: DbSession) -> IndependentTTestResponse:
    result, ar = service.run_independent_ttest(db, dataset, payload.numerical_variable, payload.grouping_variable, alpha=payload.alpha)
    cond = result.conditions
    return IndependentTTestResponse(
        analysis_result_id=ar.id,
        numerical_variable=result.numerical_variable,
        grouping_variable=result.grouping_variable,
        group_labels=result.group_labels,
        group_ns=result.group_ns,
        group_means=result.group_means,
        group_std_devs=result.group_std_devs,
        mean_difference=result.mean_difference,
        t_statistic=result.t_statistic,
        degrees_of_freedom=result.degrees_of_freedom,
        p_value=result.p_value,
        alpha=result.alpha,
        significant=result.significant,
        confidence_interval=list(result.confidence_interval),
        variant=result.variant,
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=IndependentTTestConditionsResponse(
            sample_sizes_adequate=cond.sample_sizes_adequate,
            normality_notes=cond.normality_notes,
            levene_test=LeveneResultResponse(**asdict(cond.levene_test)),
            variance_note=cond.variance_note,
            additional_warnings=cond.additional_warnings,
        ),
    )


@router.post("/paired-ttest", response_model=PairedTTestResponse, status_code=201)
def paired_ttest(dataset_id: UUID, payload: PairedTTestRequest, dataset: OwnedDataset, db: DbSession) -> PairedTTestResponse:
    result, ar = service.run_paired_ttest(db, dataset, payload.variable1, payload.variable2, alpha=payload.alpha)
    return PairedTTestResponse(
        analysis_result_id=ar.id,
        variable1=result.variable1,
        variable2=result.variable2,
        n_pairs=result.n_pairs,
        mean1=result.mean1,
        mean2=result.mean2,
        mean_difference=result.mean_difference,
        std_dev_difference=result.std_dev_difference,
        standard_error=result.standard_error,
        t_statistic=result.t_statistic,
        degrees_of_freedom=result.degrees_of_freedom,
        p_value=result.p_value,
        alpha=result.alpha,
        significant=result.significant,
        confidence_interval=list(result.confidence_interval),
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=PairedTTestConditionsResponse(**asdict(result.conditions)),
    )


# ---------------------------------------------------------------------------
# One-way ANOVA
# ---------------------------------------------------------------------------

@router.post("/one-way-anova", response_model=OneWayAnovaResponse, status_code=201)
def one_way_anova(dataset_id: UUID, payload: OneWayAnovaRequest, dataset: OwnedDataset, db: DbSession) -> OneWayAnovaResponse:
    result, ar = service.run_one_way_anova(db, dataset, payload.numerical_variable, payload.grouping_variable, alpha=payload.alpha)
    cond = result.conditions
    return OneWayAnovaResponse(
        analysis_result_id=ar.id,
        numerical_variable=result.numerical_variable,
        grouping_variable=result.grouping_variable,
        group_summaries=[GroupSummaryResponse(**asdict(g)) for g in result.group_summaries],
        n_total=result.n_total,
        k_groups=result.k_groups,
        ss_between=result.ss_between,
        ss_within=result.ss_within,
        ms_between=result.ms_between,
        ms_within=result.ms_within,
        f_statistic=result.f_statistic,
        df_between=result.df_between,
        df_within=result.df_within,
        p_value=result.p_value,
        alpha=result.alpha,
        significant=result.significant,
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=AnovaConditionsResponse(
            groups_sufficient=cond.groups_sufficient,
            observations_sufficient=cond.observations_sufficient,
            levene_test=AnovaLeveneResponse(**asdict(cond.levene_test)),
            variance_note=cond.variance_note,
            normality_notes=cond.normality_notes,
            additional_warnings=cond.additional_warnings,
        ),
        post_hoc=[PostHocComparisonResponse(**asdict(ph)) for ph in result.post_hoc] if result.post_hoc else None,
    )


# ---------------------------------------------------------------------------
# Simple linear regression
# ---------------------------------------------------------------------------

@router.post("/simple-linear-regression", response_model=SimpleLinearRegressionResponse, status_code=201)
def simple_linear_regression(dataset_id: UUID, payload: SimpleLinearRegressionRequest, dataset: OwnedDataset, db: DbSession) -> SimpleLinearRegressionResponse:
    result, ar = service.run_simple_linear_regression(db, dataset, payload.predictor, payload.outcome, alpha=payload.alpha)
    return SimpleLinearRegressionResponse(
        analysis_result_id=ar.id,
        inference_available=result.inference_available,
        predictor=result.predictor,
        outcome=result.outcome,
        n=result.n,
        slope=result.slope,
        intercept=result.intercept,
        equation=result.equation,
        r_squared=result.r_squared,
        adjusted_r_squared=result.adjusted_r_squared,
        standard_error_estimate=result.standard_error_estimate,
        standard_error_slope=result.standard_error_slope,
        f_statistic=result.f_statistic,
        f_p_value=result.f_p_value,
        t_statistic=result.t_statistic,
        t_p_value=result.t_p_value,
        alpha=result.alpha,
        significant=result.significant,
        slope_confidence_interval=list(result.slope_confidence_interval),
        residual_std_dev=result.residual_std_dev,
        decision=result.decision,
        interpretation=result.interpretation,
        conditions=RegressionConditionsResponse(**asdict(result.conditions)),
        observed_x=result.observed_x,
        observed_y=result.observed_y,
        fitted_line=FittedLineResponse(**result.fitted_line),
    )


# ---------------------------------------------------------------------------
# Persisted results  (existing, preserved)
# ---------------------------------------------------------------------------

@router.post("/multiple-linear-regression", response_model=MultipleLinearRegressionResponse, status_code=201)
def multiple_linear_regression(dataset_id: UUID, payload: MultipleLinearRegressionRequest, dataset: OwnedDataset, db: DbSession) -> MultipleLinearRegressionResponse:
    result, saved = service.run_multiple_linear_regression(db, dataset, payload.predictors, payload.outcome, alpha=payload.alpha)
    return MultipleLinearRegressionResponse(analysis_result_id=saved.id, **asdict(result))


@router.get("/results", response_model=list[AnalysisResultResponse])
def list_analysis_results(dataset_id: UUID, dataset: OwnedDataset, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 100, offset: Annotated[int, Query(ge=0)] = 0) -> list[AnalysisResultResponse]:
    return service.list_analysis_results(db, dataset, limit=limit, offset=offset)


@router.get("/results/{result_id}", response_model=AnalysisResultResponse)
def get_analysis_result(dataset_id: UUID, result_id: UUID, dataset: OwnedDataset, db: DbSession) -> AnalysisResultResponse:
    return service.get_analysis_result(db, dataset, result_id)


@router.get("/results/{result_id}/pdf", response_class=Response)
def download_analysis_result_pdf(dataset_id: UUID, result_id: UUID, dataset: OwnedDataset, db: DbSession) -> Response:
    content = report_service.export_analysis_result_pdf(db, dataset, result_id)
    return Response(content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="statify-analysis-{result_id}.pdf"', "Cache-Control": "private, no-store"})
