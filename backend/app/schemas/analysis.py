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
]


class AnalysisValidationResponse(BaseModel):
    analysis_type: str
    label: str
    allowed: bool
    reason: str | None
    warnings: list[str]


class RecommendAnalysesRequest(BaseModel):
    variables: list[str] = Field(min_length=1, max_length=2)


class ValidateAnalysisRequest(BaseModel):
    analysis_type: AnalysisTypeLiteral
    variables: list[str] = Field(min_length=1, max_length=2)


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
    row_variable: str
    column_variable: str
    alpha: float = Field(default=0.05, gt=0, lt=1)
    force: bool = Field(default=False, description="Run the test even if the expected-frequency assumptions are not met.")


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


class AnalysisResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_type: str
    result_payload: dict[str, Any]
    created_at: datetime
