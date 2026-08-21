from dataclasses import dataclass
from typing import Any

from app.data_processing.type_detection import VariableType, is_numeric_value


def is_missing(value: Any) -> bool:
    return value is None or value == ""


@dataclass
class ColumnSummary:
    name: str
    variable_type: VariableType | None
    total_count: int
    missing_count: int
    invalid_count: int
    unique_count: int


def summarize_column(name: str, variable_type: VariableType | None, values: list[Any]) -> ColumnSummary:
    missing_count = sum(1 for v in values if is_missing(v))
    present = [v for v in values if not is_missing(v)]
    invalid_count = 0
    if variable_type == "numerical":
        invalid_count = sum(1 for v in present if not is_numeric_value(v))
    unique_count = len({v for v in present})
    return ColumnSummary(
        name=name,
        variable_type=variable_type,
        total_count=len(values),
        missing_count=missing_count,
        invalid_count=invalid_count,
        unique_count=unique_count,
    )


@dataclass
class DatasetSummary:
    row_count: int
    column_count: int
    columns: list[ColumnSummary]
    has_missing_values: bool
    has_invalid_values: bool


def summarize_dataset(columns: list[tuple[str, VariableType | None]], rows: list[dict[str, Any]]) -> DatasetSummary:
    column_summaries = [summarize_column(name, variable_type, [row.get(name) for row in rows]) for name, variable_type in columns]
    return DatasetSummary(
        row_count=len(rows),
        column_count=len(columns),
        columns=column_summaries,
        has_missing_values=any(c.missing_count > 0 for c in column_summaries),
        has_invalid_values=any(c.invalid_count > 0 for c in column_summaries),
    )
