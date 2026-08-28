from datetime import datetime, timezone
import io

import pytest
from pypdf import PdfReader

from app.data_processing.validation import summarize_dataset
from app.reports.pdf_builder import ReportAnalysisEntry, build_report_pdf
from app.statistics.descriptive import compute_descriptive_statistics


def _extract_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)


def _sample_inputs():
    quality_summary = summarize_dataset([("gender", "categorical"), ("age", "numerical")], [{"gender": "M", "age": 30}, {"gender": "F", "age": 25}, {"gender": "M", "age": None}])
    descriptive_stats = [
        compute_descriptive_statistics("gender", "categorical", ["M", "F", "M"]),
        compute_descriptive_statistics("age", "numerical", [30, 25, None]),
    ]
    return quality_summary, descriptive_stats


def test_build_report_pdf_produces_valid_pdf_bytes():
    quality_summary, descriptive_stats = _sample_inputs()
    pdf_bytes = build_report_pdf(
        dataset_name="Survey",
        dataset_id="abc-123",
        source_type="csv",
        row_count=3,
        column_count=2,
        generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[],
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000


def test_build_report_pdf_contains_dataset_and_column_info():
    quality_summary, descriptive_stats = _sample_inputs()
    pdf_bytes = build_report_pdf(
        dataset_name="Survey Results 2026",
        dataset_id="abc-123",
        source_type="csv",
        row_count=3,
        column_count=2,
        generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[],
    )
    text = _extract_text(pdf_bytes)
    assert "Survey Results 2026" in text
    assert "gender" in text
    assert "age" in text


def test_build_report_pdf_with_no_analysis_results_and_empty_dataset():
    empty_summary = summarize_dataset([], [])
    pdf_bytes = build_report_pdf(
        dataset_name="Empty",
        dataset_id="xyz",
        source_type="manual",
        row_count=0,
        column_count=0,
        generated_at=datetime.now(timezone.utc),
        quality_summary=empty_summary,
        descriptive_stats=[],
        analysis_results=[],
    )
    assert pdf_bytes.startswith(b"%PDF")
    text = _extract_text(pdf_bytes)
    assert "No columns to summarize" in text
    assert "No columns available for descriptive statistics" in text


def test_build_report_pdf_includes_chi_square_section_with_non_causal_language():
    quality_summary, descriptive_stats = _sample_inputs()
    chi_square_payload = {
        "contingency_table": {
            "row_variable": "gender",
            "column_variable": "response",
            "row_labels": ["F", "M"],
            "column_labels": ["No", "Yes"],
            "observed": [[10, 20], [20, 10]],
            "row_totals": [30, 30],
            "column_totals": [30, 30],
            "grand_total": 60,
        },
        "chi_square": {
            "statistic": 6.6667,
            "degrees_of_freedom": 1,
            "p_value": 0.0098,
            "alpha": 0.05,
            "significant": True,
            "decision": "Reject the null hypothesis of independence.",
            "interpretation": "There is a statistically significant association between gender and response (p = 0.0098 < \u03b1 = 0.05).",
            "conditions": {"minimum_expected_count": 15.0, "cells_below_five": 0, "total_cells": 4, "percent_cells_below_five": 0.0, "met": True, "warnings": []},
        },
    }
    entry = ReportAnalysisEntry(id="result-1", analysis_type="chi_square_test_of_independence", created_at=datetime.now(timezone.utc), result_payload=chi_square_payload)

    pdf_bytes = build_report_pdf(
        dataset_name="Survey",
        dataset_id="abc-123",
        source_type="csv",
        row_count=60,
        column_count=2,
        generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    text = _extract_text(pdf_bytes)
    assert "Chi-Square Test of Independence" in text
    assert "statistically significant association" in text
    assert "causes" not in text.lower()


def test_build_report_pdf_flags_unmet_chi_square_conditions():
    quality_summary, descriptive_stats = _sample_inputs()
    payload = {
        "contingency_table": {
            "row_variable": "a",
            "column_variable": "b",
            "row_labels": ["x", "y"],
            "column_labels": ["p", "q"],
            "observed": [[1, 1], [1, 20]],
            "row_totals": [2, 21],
            "column_totals": [2, 21],
            "grand_total": 23,
        },
        "chi_square": {
            "statistic": 1.0,
            "degrees_of_freedom": 1,
            "p_value": 0.3,
            "alpha": 0.05,
            "significant": False,
            "decision": "Fail to reject the null hypothesis of independence.",
            "interpretation": "There is no statistically significant association between a and b.",
            "conditions": {"minimum_expected_count": 0.17, "cells_below_five": 4, "total_cells": 4, "percent_cells_below_five": 100.0, "met": False, "warnings": ["100.0% of cells have an expected count below 5, which exceeds the 20% threshold (Cochran's rule)."]},
        },
    }
    entry = ReportAnalysisEntry(id="result-2", analysis_type="chi_square_test_of_independence", created_at=datetime.now(timezone.utc), result_payload=payload)
    pdf_bytes = build_report_pdf(
        dataset_name="Small",
        dataset_id="xyz",
        source_type="manual",
        row_count=23,
        column_count=2,
        generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    text = _extract_text(pdf_bytes)
    assert "Caution" in text
    assert "Cochran" in text


def test_build_report_pdf_unrecognized_analysis_type_does_not_crash():
    quality_summary, descriptive_stats = _sample_inputs()
    entry = ReportAnalysisEntry(id="result-3", analysis_type="future_test_type", created_at=datetime.now(timezone.utc), result_payload={"anything": "here"})
    pdf_bytes = build_report_pdf(
        dataset_name="Survey",
        dataset_id="abc",
        source_type="csv",
        row_count=3,
        column_count=2,
        generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    assert pdf_bytes.startswith(b"%PDF")
