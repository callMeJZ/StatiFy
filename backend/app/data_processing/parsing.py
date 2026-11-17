import csv
import io
import math
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any
from zipfile import ZipFile

import pandas as pd
from app.data_processing.cells import MAX_ROWS, MAX_COLUMNS, MAX_CELLS, MAX_FILE_BYTES, validate_cell, validate_dimensions

MAX_IMPORT_ROWS = MAX_ROWS
MAX_IMPORT_COLUMNS = MAX_COLUMNS
MAX_EXCEL_EXPANDED_BYTES = 100_000_000


class DatasetParseError(ValueError):
    """An upload cannot be safely parsed as tabular data."""


@dataclass
class ParsedTable:
    column_names: list[str]
    rows: list[dict[str, Any]]


def _normalize_cell(value: Any) -> Any:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, (date, datetime, time, pd.Timestamp)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if pd.isna(value):
        return None
    validate_cell(value)
    return value


def _validate_header(raw_header: list[Any]) -> list[str]:
    names = [str(name).strip() if name is not None else "" for name in raw_header]
    if not names or any(not name for name in names):
        raise DatasetParseError("Every column must have a name; unnamed columns are not supported.")
    if any(len(name) > 255 for name in names):
        raise DatasetParseError("Column names must be 255 characters or fewer.")
    if len(set(names)) != len(names):
        raise DatasetParseError("Duplicate column names were found. Column names must be unique.")
    return names


def parse_csv(file_bytes: bytes, *, max_rows: int = MAX_ROWS, max_columns: int = MAX_COLUMNS, max_cells: int = MAX_CELLS) -> ParsedTable:
    try:
        text = file_bytes.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text), strict=True)
        names = _validate_header(next(reader))
        validate_dimensions(0, len(names), max_rows, max_columns, max_cells)
        count = 0
        for record in reader:
            if not record:
                continue
            if len(record) != len(names):
                raise DatasetParseError(f"CSV record ending at line {reader.line_num} has {len(record)} fields; expected {len(names)}. No data was imported.")
            count += 1
            validate_dimensions(count, len(names), max_rows, max_columns, max_cells)
            for value in record:
                validate_cell(value)
        df = pd.read_csv(io.StringIO(text), nrows=max_rows + 1)
        df.columns = names
        rows = [{name: _normalize_cell(value) for name, value in row.items()} for row in df.to_dict(orient="records")]
        return ParsedTable(names, rows)
    except DatasetParseError:
        raise
    except (ValueError, UnicodeDecodeError, StopIteration, csv.Error) as exc:
        raise DatasetParseError(f"Could not read the file as CSV: {exc}") from None


def parse_excel(file_bytes: bytes, *, max_rows: int = MAX_ROWS, max_columns: int = MAX_COLUMNS, max_cells: int = MAX_CELLS, max_expanded_bytes: int = MAX_EXCEL_EXPANDED_BYTES) -> ParsedTable:
    workbook = None
    try:
        import openpyxl
        with ZipFile(io.BytesIO(file_bytes)) as archive:
            if len(archive.infolist()) > 2_000 or sum(item.file_size for item in archive.infolist()) > max_expanded_bytes:
                raise DatasetParseError("The Excel workbook expands beyond the supported size.")
        workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        worksheet = workbook.worksheets[0]
        if (worksheet.max_column or 0) > max_columns:
            raise DatasetParseError(f"The file has more than {max_columns} columns.")
        records = worksheet.iter_rows(values_only=True)
        names = _validate_header(list(next(records)))
        validate_dimensions(0, len(names), max_rows, max_columns, max_cells)
        rows = []
        for record in records:
            validate_dimensions(len(rows) + 1, len(names), max_rows, max_columns, max_cells)
            if len(record) != len(names):
                raise DatasetParseError("The Excel rows do not match the header.")
            rows.append({name: _normalize_cell(value) for name, value in zip(names, record)})
        return ParsedTable(names, rows)
    except DatasetParseError:
        raise
    except Exception as exc:
        raise DatasetParseError(f"Could not read the file as Excel: {exc}") from None
    finally:
        if workbook is not None:
            workbook.close()


def parse_upload(filename: str, file_bytes: bytes, **limits: int) -> tuple[ParsedTable, str]:
    if len(file_bytes) > MAX_FILE_BYTES:
        raise DatasetParseError("Files must be 25 MB or smaller.")
    lowered = filename.lower()
    if lowered.endswith(".csv"):
        limits.pop("max_expanded_bytes", None)
        return parse_csv(file_bytes, **limits), "csv"
    if lowered.endswith(".xls"):
        raise DatasetParseError("The legacy .xls format is not supported. Please save the file as .xlsx or .csv and re-upload.")
    if lowered.endswith(".xlsx"):
        return parse_excel(file_bytes, **limits), "excel"
    raise DatasetParseError("Unsupported file type. Upload a .csv or .xlsx file.")
