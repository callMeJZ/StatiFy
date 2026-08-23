from typing import Any, Literal

from pydantic import BaseModel

VariableTypeLiteral = Literal["categorical", "ordinal", "numerical"]
VarianceTypeLiteral = Literal["sample", "population"]


class DescriptiveStatisticsResponse(BaseModel):
    column: str
    variable_type: VariableTypeLiteral | None
    n: int
    missing_count: int
    invalid_count: int
    frequency: dict[str, int]
    percentage: dict[str, float]
    mode: list[Any]
    mean: float | None
    median: float | None
    minimum: float | None
    maximum: float | None
    range: float | None
    variance: float | None
    standard_deviation: float | None
    variance_type: VarianceTypeLiteral | None
    notes: list[str]
