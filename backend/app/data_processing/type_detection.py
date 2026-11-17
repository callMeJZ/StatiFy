import math
from typing import Any, Literal

VariableType = Literal["categorical", "ordinal", "numerical"]

# Ordinal is never auto-detected: ordering cannot be inferred from raw values alone,
# so columns default to "categorical" or "numerical" and the user promotes to
# "ordinal" manually when the categories have a meaningful order.


def is_numeric_value(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        try:
            return math.isfinite(value)
        except OverflowError:
            return False
    if isinstance(value, str):
        try:
            return math.isfinite(float(value.strip()))
        except ValueError:
            return False
    return False


def detect_column_type(values: list[Any]) -> VariableType:
    non_null = [v for v in values if v is not None and v != ""]
    if not non_null:
        return "categorical"
    numeric_count = sum(1 for v in non_null if is_numeric_value(v))
    if numeric_count == len(non_null):
        return "numerical"
    return "categorical"


def detect_column_types(column_names: list[str], rows: list[dict[str, Any]]) -> dict[str, VariableType]:
    return {name: detect_column_type([row.get(name) for row in rows]) for name in column_names}
