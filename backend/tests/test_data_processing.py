import io

import pandas as pd
import pytest

from app.data_processing.parsing import DatasetParseError, parse_csv, parse_excel, parse_upload
from app.data_processing.type_detection import detect_column_type, detect_column_types
from app.data_processing.validation import summarize_column, summarize_dataset


def test_parse_csv_extracts_columns_and_rows():
    table = parse_csv(b"name,age\nAlice,30\nBob,25\n")
    assert table.column_names == ["name", "age"]
    assert table.rows == [{"name": "Alice", "age": 30}, {"name": "Bob", "age": 25}]


def test_parse_csv_normalizes_missing_values_to_none():
    table = parse_csv(b"name,age\nAlice,30\nBob,\n")
    assert table.rows[1]["age"] is None


def test_parse_csv_rejects_duplicate_column_names():
    with pytest.raises(DatasetParseError):
        parse_csv(b"name,name\nAlice,Bob\n")


def test_parse_csv_rejects_unnamed_column():
    with pytest.raises(DatasetParseError):
        parse_csv(b",age\nAlice,30\n")


def test_parse_excel_extracts_columns_and_rows():
    df = pd.DataFrame({"gender": ["M", "F"], "score": [88.5, 91.0]})
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False)
    table = parse_excel(buffer.getvalue())
    assert table.column_names == ["gender", "score"]
    assert table.rows[0] == {"gender": "M", "score": 88.5}


def test_parse_upload_dispatches_by_extension():
    _, source_type = parse_upload("data.csv", b"a,b\n1,2\n")
    assert source_type == "csv"


def test_parse_upload_rejects_unsupported_extension():
    with pytest.raises(DatasetParseError):
        parse_upload("data.txt", b"a,b\n1,2\n")


def test_parse_upload_rejects_legacy_xls_format():
    with pytest.raises(DatasetParseError, match="legacy .xls format"):
        parse_upload("data.xls", b"fake-xls-content")


def test_parse_upload_accepts_xlsx_extension():
    # We can't easily create a valid xlsx in tests, but verify .xlsx routes to parse_excel
    with pytest.raises(DatasetParseError, match="Could not read"):
        parse_upload("data.xlsx", b"not-a-real-xlsx")


def test_detect_column_type_numerical_when_all_values_numeric():
    assert detect_column_type([1, 2, 3.5, "4"]) == "numerical"


def test_detect_column_type_categorical_when_any_value_non_numeric():
    assert detect_column_type(["Male", "Female", "Male"]) == "categorical"


def test_detect_column_type_ignores_missing_values():
    assert detect_column_type([1, 2, None, ""]) == "numerical"


def test_detect_column_type_defaults_to_categorical_when_all_missing():
    assert detect_column_type([None, None]) == "categorical"


def test_detect_column_types_maps_each_column():
    rows = [{"age": 30, "gender": "M"}, {"age": 25, "gender": "F"}]
    assert detect_column_types(["age", "gender"], rows) == {"age": "numerical", "gender": "categorical"}


def test_summarize_column_counts_missing_and_invalid_for_numerical():
    summary = summarize_column("age", "numerical", [25, None, "abc", 40, ""])
    assert summary.total_count == 5
    assert summary.missing_count == 2
    assert summary.invalid_count == 1
    assert summary.unique_count == 3


def test_summarize_column_categorical_has_no_invalid_values():
    summary = summarize_column("gender", "categorical", ["M", "F", None, "unexpected-but-valid"])
    assert summary.missing_count == 1
    assert summary.invalid_count == 0


def test_summarize_dataset_flags_missing_and_invalid_values():
    rows = [{"age": 25, "gender": "M"}, {"age": "n/a", "gender": None}]
    summary = summarize_dataset([("age", "numerical"), ("gender", "categorical")], rows)
    assert summary.row_count == 2
    assert summary.column_count == 2
    assert summary.has_missing_values is True
    assert summary.has_invalid_values is True
