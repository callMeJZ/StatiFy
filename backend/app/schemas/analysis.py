from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AnalysisTypeLiteral = Literal[
    "frequency",
    "percentage",
    "mode",
    "mean",
    "median",
    "minimum",
    "maximum",
    "range",
    "variance",
    "standard_deviation",
    "cross_tabulation",
    "chi_square_test_of_independence",
    "one_sample_ttest",
    "independent_ttest",
    "paired_ttest",
    "one_way_anova",
    "simple_linear_regression",
    "multiple_linear_regression",
]


class AnalysisValidationResponse(BaseModel):
    analysis_type: str
    label: str
    allowed: bool
    reason: str | None
    warnings: list[str]


class RecommendAnalysesRequest(BaseModel):
    variables: list[str] = Field(min_length=1, max_length=11)


class ValidateAnalysisRequest(BaseModel):
    analysis_type: AnalysisTypeLiteral
    variables: list[str] = Field(min_length=1, max_length=11)


# ---------------------------------------------------------------------------
# Cross-tabulation & Chi-Square  (existing, preserved)
# ---------------------------------------------------------------------------

class CrossTabulationRequest(BaseModel):
    row_variable: str
    column_variable: str


class ContingencyTableResponse(BaseModel):
    row_variable: str
    column_variable: str
    row_labels: list[str]
    column_labels: list[str]
    observed: list[list[int]]
    row_totals: list[int]
    column_totals: list[int]
    grand_total: int
    row_percentages: list[list[float]]
    column_percentages: list[list[float]]
    total_percentages: list[list[float]]


class ChiSquareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row_variable: str
    column_variable: str
    alpha: float = Field(default=0.05, gt=0, lt=1)


class ChiSquareConditionsResponse(BaseModel):
    minimum_expected_count: float
    cells_below_five: int
    total_cells: int
    percent_cells_below_five: float
    met: bool
    warnings: list[str]


class ChiSquareResultResponse(BaseModel):
    analysis_result_id: UUID
    row_variable: str
    column_variable: str
    contingency_table: ContingencyTableResponse
    expected: list[list[float]]
    statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    decision: str
    interpretation: str
    conditions: ChiSquareConditionsResponse


# ---------------------------------------------------------------------------
# One-sample t-test
# ---------------------------------------------------------------------------

class OneSampleTTestRequest(BaseModel):
    variable: str
    reference_value: float = Field(allow_inf_nan=False)
    alpha: float = Field(default=0.05, gt=0, lt=1)


class TTestConditionsResponse(BaseModel):
    sample_size_adequate: bool
    normality_note: str
    additional_warnings: list[str] = []


class OneSampleTTestResponse(BaseModel):
    analysis_result_id: UUID
    variable: str
    n: int
    mean: float
    reference_value: float
    mean_difference: float
    standard_error: float
    t_statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: list[float]
    decision: str
    interpretation: str
    conditions: TTestConditionsResponse


# ---------------------------------------------------------------------------
# Independent-samples t-test
# ---------------------------------------------------------------------------

class IndependentTTestRequest(BaseModel):
    numerical_variable: str
    grouping_variable: str
    alpha: float = Field(default=0.05, gt=0, lt=1)


class LeveneResultResponse(BaseModel):
    f_statistic: float | None
    p_value: float | None
    equal_variances: bool


class IndependentTTestConditionsResponse(BaseModel):
    sample_sizes_adequate: bool
    normality_notes: dict[str, str]
    levene_test: LeveneResultResponse
    variance_note: str
    additional_warnings: list[str] = []


class IndependentTTestResponse(BaseModel):
    analysis_result_id: UUID
    numerical_variable: str
    grouping_variable: str
    group_labels: list[str]
    group_ns: list[int]
    group_means: list[float]
    group_std_devs: list[float]
    mean_difference: float
    t_statistic: float
    degrees_of_freedom: float
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: list[float]
    variant: str
    decision: str
    interpretation: str
    conditions: IndependentTTestConditionsResponse


# ---------------------------------------------------------------------------
# Paired-samples t-test
# ---------------------------------------------------------------------------

class PairedTTestRequest(BaseModel):
    variable1: str
    variable2: str
    alpha: float = Field(default=0.05, gt=0, lt=1)


class PairedTTestConditionsResponse(BaseModel):
    n_pairs: int
    sample_size_adequate: bool
    normality_note: str
    additional_warnings: list[str] = []


class PairedTTestResponse(BaseModel):
    analysis_result_id: UUID
    variable1: str
    variable2: str
    n_pairs: int
    mean1: float
    mean2: float
    mean_difference: float
    std_dev_difference: float
    standard_error: float
    t_statistic: float
    degrees_of_freedom: int
    p_value: float
    alpha: float
    significant: bool
    confidence_interval: list[float]
    decision: str
    interpretation: str
    conditions: PairedTTestConditionsResponse


# ---------------------------------------------------------------------------
# One-way ANOVA
# ---------------------------------------------------------------------------

class OneWayAnovaRequest(BaseModel):
    numerical_variable: str
    grouping_variable: str
    alpha: float = Field(default=0.05, gt=0, lt=1)


class GroupSummaryResponse(BaseModel):
    label: str
    n: int
    mean: float
    std_dev: float
    minimum: float
    maximum: float


class PostHocComparisonResponse(BaseModel):
    group1: str
    group2: str
    mean_difference: float
    t_statistic: float
    p_value: float
    bonferroni_alpha: float
    significant: bool


class AnovaLeveneResponse(BaseModel):
    f_statistic: float | None
    p_value: float | None
    equal_variances: bool


class AnovaConditionsResponse(BaseModel):
    groups_sufficient: bool
    observations_sufficient: bool
    levene_test: AnovaLeveneResponse
    variance_note: str
    normality_notes: dict[str, str]
    additional_warnings: list[str] = []


class OneWayAnovaResponse(BaseModel):
    analysis_result_id: UUID
    numerical_variable: str
    grouping_variable: str
    group_summaries: list[GroupSummaryResponse]
    n_total: int
    k_groups: int
    ss_between: float
    ss_within: float
    ms_between: float
    ms_within: float
    f_statistic: float
    df_between: int
    df_within: int
    p_value: float
    alpha: float
    significant: bool
    decision: str
    interpretation: str
    conditions: AnovaConditionsResponse
    post_hoc: list[PostHocComparisonResponse] | None = None


# ---------------------------------------------------------------------------
# Simple linear regression
# ---------------------------------------------------------------------------

class SimpleLinearRegressionRequest(BaseModel):
    predictor: str
    outcome: str
    alpha: float = Field(default=0.05, gt=0, lt=1)


class RegressionConditionsResponse(BaseModel):
    sufficient_observations: bool
    predictor_has_variance: bool
    r_squared_note: str
    normality_note: str
    additional_warnings: list[str] = []


class FittedLineResponse(BaseModel):
    x_min: float
    x_max: float
    y_min: float
    y_max: float


class SimpleLinearRegressionResponse(BaseModel):
    analysis_result_id: UUID
    inference_available: bool = True
    predictor: str
    outcome: str
    n: int
    slope: float
    intercept: float
    equation: str
    r_squared: float
    adjusted_r_squared: float
    standard_error_estimate: float
    standard_error_slope: float
    f_statistic: float | None
    f_p_value: float | None
    t_statistic: float | None
    t_p_value: float | None
    alpha: float
    significant: bool
    slope_confidence_interval: list[float]
    residual_std_dev: float
    decision: str
    interpretation: str
    conditions: RegressionConditionsResponse
    observed_x: list[float]
    observed_y: list[float]
    fitted_line: FittedLineResponse


# ---------------------------------------------------------------------------
# Generic persisted result  (existing, preserved)
# ---------------------------------------------------------------------------

class MultipleLinearRegressionRequest(BaseModel):
    predictors: list[str] = Field(min_length=2, max_length=10)
    outcome: str = Field(min_length=1)
    alpha: float = Field(default=0.05, gt=0, lt=1)


class RegressionCoefficientResponse(BaseModel):
    variable: str
    is_intercept: bool
    estimate: float
    standard_error: float | None
    t_statistic: float | None
    p_value: float | None
    confidence_interval: list[float]
    vif: float | None


class MultipleRegressionConditionsResponse(BaseModel):
    sufficient_observations: bool
    full_rank: bool
    normality_note: str
    additional_warnings: list[str]


class PredictorCorrelationResponse(BaseModel):
    predictor: str
    pearson_r: float
    slope: float
    intercept: float


class MultipleLinearRegressionResponse(BaseModel):
    analysis_result_id: UUID
    predictors: list[str]
    outcome: str
    n: int
    excluded_rows: int
    degrees_of_freedom: int
    coefficients: list[RegressionCoefficientResponse]
    equation: str
    r_squared: float
    adjusted_r_squared: float
    standard_error_estimate: float
    f_statistic: float | None
    f_p_value: float | None
    alpha: float
    significant: bool
    inference_available: bool
    decision: str
    interpretation: str
    conditions: MultipleRegressionConditionsResponse
    observed_x: list[list[float]]
    predictor_correlations: list[PredictorCorrelationResponse]
    calculations: dict[str, Any]
    observed_y: list[float]
    fitted_y: list[float]
    residuals: list[float]


class AnalysisResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_type: str
    result_payload: dict[str, Any]
    created_at: datetime
    is_stale: bool = True
