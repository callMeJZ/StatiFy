"""Shared limits and scalar-cell contract for imports and manual edits."""
import math
from typing import Any

MAX_ROWS = 50_000
MAX_COLUMNS = 500
MAX_CELLS = 1_000_000
MAX_FILE_BYTES = 25_000_000
MAX_CELL_CHARACTERS = 100_000


def validate_cell(value: Any) -> None:
    if value is None or isinstance(value, bool):
        return
    if not isinstance(value, (str, int, float)):
        raise ValueError("Cells must contain text, finite numbers, booleans, or null; nested objects and arrays are not supported.")
    if isinstance(value, str):
        if len(value) > MAX_CELL_CHARACTERS:
            raise ValueError("A cell contains too much text.")
        try:
            numeric = float(value)
        except ValueError:
            return
    else:
        try:
            numeric = float(value)
        except OverflowError:
            raise ValueError("Numeric values must be finite.") from None
    if not math.isfinite(numeric):
        raise ValueError("Numeric values must be finite; NaN and infinity are not supported.")


def validate_values(values: dict[str, Any]) -> dict[str, Any]:
    for value in values.values():
        validate_cell(value)
    return values


def validate_dimensions(row_count: int, column_count: int, max_rows: int = MAX_ROWS, max_columns: int = MAX_COLUMNS, max_cells: int = MAX_CELLS) -> None:
    if column_count > max_columns or row_count > max_rows or row_count * column_count > max_cells:
        raise ValueError(f"Dataset limits: {max_rows:,} rows, {max_columns:,} columns, and {max_cells:,} cells.")
