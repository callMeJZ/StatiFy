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


def test_report_cover_uses_actual_summary_values_and_has_detail_pages():
    quality_summary, descriptive_stats = _sample_inputs()
    pdf_bytes = build_report_pdf(
        dataset_name="Survey Results 2026",
        dataset_id="abc-123",
        source_type="csv",
        row_count=3,
        column_count=2,
        generated_at=datetime(2026, 9, 30, 9, 45, tzinfo=timezone.utc),
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=[],
    )
    pages = PdfReader(io.BytesIO(pdf_bytes)).pages
    assert len(pages) >= 2
    cover = pages[0].extract_text()
    details = "\n".join(page.extract_text() for page in pages[1:])
    assert "Statistical Analysis Report" in cover
    assert "Survey Results 2026" in cover
    assert "Rows" in cover and "Columns" in cover and "Missing values" in cover
    assert "Variable Classification" in cover
    assert "Descriptive Statistics" in cover
    assert "No saved statistical analysis is included" in cover
    assert "Dataset Information" in details
    assert "Data Quality Summary" in details


def test_report_cover_shows_saved_analysis_without_inventing_result():
    quality_summary, descriptive_stats = _sample_inputs()
    entry = ReportAnalysisEntry(
        id="t-1",
        analysis_type="one_sample_ttest",
        created_at=datetime(2026, 9, 30, tzinfo=timezone.utc),
        result_payload={
            "variable": "age", "n": 2, "mean": 27.5, "reference_value": 25,
            "mean_difference": 2.5, "t_statistic": 0.5,
            "degrees_of_freedom": 1, "p_value": 0.7048, "alpha": 0.05,
            "decision": "Fail to reject the null hypothesis.",
            "interpretation": "The result does not establish a difference from the reference value.",
        },
    )
    pdf_bytes = build_report_pdf(
        dataset_name="Survey", dataset_id="abc", source_type="csv",
        row_count=3, column_count=2,
        generated_at=datetime(2026, 9, 30, tzinfo=timezone.utc),
        quality_summary=quality_summary, descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    cover = PdfReader(io.BytesIO(pdf_bytes)).pages[0].extract_text()
    assert "One-Sample t-Test" in cover
    assert "0.7048" in cover
    assert "does not establish a difference" in cover


def test_report_handles_long_user_labels_in_detail_tables():
    name = "Long research dataset " + "A" * 110 + " & follow-up"
    column_name = "participant_" + "measurement_" * 6 + "score"
    summary = summarize_dataset([(column_name, "numerical")], [{column_name: 12}])
    stats = [compute_descriptive_statistics(column_name, "numerical", [12])]
    pdf_bytes = build_report_pdf(
        dataset_name=name, dataset_id="long-labels", source_type="manual",
        row_count=1, column_count=1,
        generated_at=datetime(2026, 9, 30, tzinfo=timezone.utc),
        quality_summary=summary, descriptive_stats=stats, analysis_results=[],
    )
    pages = PdfReader(io.BytesIO(pdf_bytes)).pages
    assert len(pages) >= 2
    details = "\n".join(page.extract_text() for page in pages[1:])
    assert "Long research dataset" in details
    assert "follow-up" in details
    assert "participant_" in details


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


def test_build_report_pdf_includes_ttest_section():
    quality_summary, descriptive_stats = _sample_inputs()
    payload = {
        "variable": "score",
        "n": 10,
        "mean": 24.0,
        "reference_value": 20.0,
        "mean_difference": 4.0,
        "standard_error": 1.5,
        "t_statistic": 2.667,
        "degrees_of_freedom": 9,
        "p_value": 0.026,
        "alpha": 0.05,
        "significant": True,
        "confidence_interval": [0.607, 7.393],
        "decision": "Reject the null hypothesis.",
        "interpretation": "The sample mean (24.0) is significantly different from the reference value (20.0).",
        "conditions": {"sample_size_adequate": True, "normality_note": "Sample size (n=10) is < 30.", "additional_warnings": []},
    }
    entry = ReportAnalysisEntry(id="ttest-1", analysis_type="one_sample_ttest", created_at=datetime.now(timezone.utc), result_payload=payload)
    pdf_bytes = build_report_pdf(
        dataset_name="Test", dataset_id="x", source_type="csv", row_count=10,
        column_count=1, generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary, descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    text = _extract_text(pdf_bytes)
    assert "One-Sample t-Test" in text
    assert "Reject" in text


def test_build_report_pdf_includes_anova_section():
    quality_summary, descriptive_stats = _sample_inputs()
    payload = {
        "numerical_variable": "score",
        "grouping_variable": "group",
        "group_summaries": [
            {"label": "A", "n": 5, "mean": 3.0, "std_dev": 1.58, "minimum": 1.0, "maximum": 5.0},
            {"label": "B", "n": 5, "mean": 6.0, "std_dev": 1.58, "minimum": 4.0, "maximum": 8.0},
            {"label": "C", "n": 5, "mean": 9.0, "std_dev": 1.58, "minimum": 7.0, "maximum": 11.0},
        ],
        "n_total": 15, "k_groups": 3,
        "ss_between": 90.0, "ss_within": 30.0,
        "ms_between": 45.0, "ms_within": 2.5,
        "f_statistic": 18.0, "df_between": 2, "df_within": 12,
        "p_value": 0.0003, "alpha": 0.05, "significant": True,
        "decision": "Reject the null hypothesis.",
        "interpretation": "There is a significant difference.",
        "conditions": {"groups_sufficient": True, "observations_sufficient": True, "levene_test": {"f_statistic": 0.0, "p_value": 1.0, "equal_variances": True}, "variance_note": "OK", "normality_notes": {}, "additional_warnings": []},
        "post_hoc": [
            {"group1": "A", "group2": "B", "mean_difference": -3.0, "t_statistic": -3.0, "p_value": 0.01, "bonferroni_alpha": 0.0167, "significant": True},
            {"group1": "A", "group2": "C", "mean_difference": -6.0, "t_statistic": -6.0, "p_value": 0.0001, "bonferroni_alpha": 0.0167, "significant": True},
            {"group1": "B", "group2": "C", "mean_difference": -3.0, "t_statistic": -3.0, "p_value": 0.01, "bonferroni_alpha": 0.0167, "significant": True},
        ],
    }
    entry = ReportAnalysisEntry(id="anova-1", analysis_type="one_way_anova", created_at=datetime.now(timezone.utc), result_payload=payload)
    pdf_bytes = build_report_pdf(
        dataset_name="Test", dataset_id="x", source_type="csv", row_count=15,
        column_count=2, generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary, descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    text = _extract_text(pdf_bytes)
    assert "One-Way ANOVA" in text
    assert "Post-Hoc" in text


def test_build_report_pdf_includes_regression_section():
    quality_summary, descriptive_stats = _sample_inputs()
    payload = {
        "predictor": "hours", "outcome": "score", "n": 10,
        "slope": 5.0, "intercept": 10.0,
        "equation": "Ŷ = 5.0000X + 10.0000",
        "r_squared": 0.85, "adjusted_r_squared": 0.83,
        "standard_error_estimate": 3.0, "standard_error_slope": 0.8,
        "f_statistic": 45.0, "f_p_value": 0.0001,
        "t_statistic": 6.7, "t_p_value": 0.0001,
        "alpha": 0.05, "significant": True,
        "slope_confidence_interval": [3.2, 6.8],
        "residual_std_dev": 3.0,
        "decision": "Reject the null hypothesis (slope = 0).",
        "interpretation": "There is a significant linear association.",
        "conditions": {"sufficient_observations": True, "predictor_has_variance": True, "r_squared_note": "Strong.", "normality_note": "OK.", "additional_warnings": []},
        "observed_x": [1, 2, 3], "observed_y": [15, 20, 25],
        "fitted_line": {"x_min": 1, "x_max": 3, "y_min": 15, "y_max": 25},
    }
    entry = ReportAnalysisEntry(id="reg-1", analysis_type="simple_linear_regression", created_at=datetime.now(timezone.utc), result_payload=payload)
    pdf_bytes = build_report_pdf(
        dataset_name="Test", dataset_id="x", source_type="csv", row_count=10,
        column_count=2, generated_at=datetime.now(timezone.utc),
        quality_summary=quality_summary, descriptive_stats=descriptive_stats,
        analysis_results=[entry],
    )
    text = _extract_text(pdf_bytes)
    assert "Simple Linear Regression" in text
    assert "5.0000" in text
