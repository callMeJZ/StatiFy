import csv
import io
import math
from dataclasses import dataclass
from typing import Any

import pandas as pd

MAX_IMPORT_ROWS = 50_000
MAX_IMPORT_COLUMNS = 500


class DatasetParseError(ValueError):
    """Raised when an uploaded file cannot be parsed into a tabular dataset."""


@dataclass
class ParsedTable:
    column_names: list[str]
    rows: list[dict[str, Any]]


def _normalize_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def _validate_header(raw_header: list[Any]) -> list[str]:
    column_names = [str(name).strip() if name is not None else "" for name in raw_header]
    if any(name == "" for name in column_names):
        raise DatasetParseError("The file contains an unnamed column. Every column must have a name.")
    if len(set(column_names)) != len(column_names):
        raise DatasetParseError("Duplicate column names were found in the file. Column names must be unique.")
    return column_names


def _dataframe_to_table(df: pd.DataFrame, column_names: list[str]) -> ParsedTable:
    if len(column_names) == 0:
        raise DatasetParseError("The file does not contain any columns.")
    if len(column_names) > MAX_IMPORT_COLUMNS:
        raise DatasetParseError(f"The file has more than {MAX_IMPORT_COLUMNS} columns, which is not supported.")
    if df.shape[0] > MAX_IMPORT_ROWS:
        raise DatasetParseError(f"The file has more than {MAX_IMPORT_ROWS} rows, which is not supported.")

    df.columns = column_names
    df = df.where(pd.notnull(df), None)
    rows = [{name: _normalize_cell(value) for name, value in record.items()} for record in df.to_dict(orient="records")]
    return ParsedTable(column_names=column_names, rows=rows)


def parse_csv(file_bytes: bytes) -> ParsedTable:
    try:
        text = file_bytes.decode("utf-8-sig")
        header_line = next(csv.reader(io.StringIO(text)))
    except (UnicodeDecodeError, StopIteration) as exc:
        raise DatasetParseError(f"Could not read the file as CSV: {exc}") from None
    column_names = _validate_header(header_line)
    try:
        df = pd.read_csv(io.StringIO(text))
    except Exception as exc:
        raise DatasetParseError(f"Could not read the file as CSV: {exc}") from None
    return _dataframe_to_table(df, column_names)


def parse_excel(file_bytes: bytes) -> ParsedTable:
    try:
        import openpyxl

        workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        worksheet = workbook.active
        header_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True))
        workbook.close()
    except Exception as exc:
        raise DatasetParseError(f"Could not read the file as Excel: {exc}") from None
    column_names = _validate_header(list(header_row))
    try:
        df = pd.read_excel(io.BytesIO(file_bytes))
    except Exception as exc:
        raise DatasetParseError(f"Could not read the file as Excel: {exc}") from None
    return _dataframe_to_table(df, column_names)


def parse_upload(filename: str, file_bytes: bytes) -> tuple[ParsedTable, str]:
    lowered = filename.lower()
    if lowered.endswith(".csv"):
        return parse_csv(file_bytes), "csv"
    if lowered.endswith(".xlsx") or lowered.endswith(".xls"):
        return parse_excel(file_bytes), "excel"
    raise DatasetParseError("Unsupported file type. Upload a .csv or .xlsx file.")
