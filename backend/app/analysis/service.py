from dataclasses import asdict
import json
import math
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.anova import AnovaError, OneWayAnovaResult, compute_one_way_anova
from app.analysis.chi_square import ChiSquareNotApplicableError, ChiSquareResult, compute_chi_square
from app.analysis.cross_tabulation import ContingencyTable, cross_tabulate
from app.analysis.regression import RegressionError, SimpleLinearRegressionResult, compute_simple_linear_regression
from app.analysis.multiple_regression import MultipleLinearRegressionResult, compute_multiple_linear_regression
from app.analysis.registry import AnalysisType, AnalysisValidation, evaluate_all_analyses, validate_compatibility
from app.analysis.t_test import (
    IndependentTTestResult,
    OneSampleTTestResult,
    PairedTTestResult,
    TTestError,
    compute_independent_ttest,
    compute_one_sample_ttest,
    compute_paired_ttest,
)
from app.data_processing.type_detection import is_numeric_value
from app.data_processing.validation import is_missing
from app.models import AnalysisResult, Dataset, DatasetColumn, DatasetRow
from app.datasets.snapshot import lock_dataset, dataset_fingerprint


def _get_column_types(db: Session, dataset: Dataset, names: list[str]) -> list:
    columns = {c.name: c for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))}
    unknown = set(names) - set(columns)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    return [columns[name].variable_type for name in names]


def _get_column_by_name(db: Session, dataset: Dataset, name: str) -> DatasetColumn:
    columns = {c.name: c for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))}
    if name not in columns:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column: {name}")
    return columns[name]


def recommend_analyses(db: Session, dataset: Dataset, variable_names: list[str]) -> list[AnalysisValidation]:
    if len(set(variable_names)) != len(variable_names):
        raise HTTPException(400, "Choose different variables for recommendations.")
    variable_types = _get_column_types(db, dataset, variable_names)
    return evaluate_all_analyses(variable_types)


def validate_analysis(db: Session, dataset: Dataset, analysis_type: AnalysisType, variable_names: list[str]) -> AnalysisValidation:
    variable_types = _get_column_types(db, dataset, variable_names)
    return validate_compatibility(analysis_type, variable_types)


def _get_paired_values(db: Session, dataset: Dataset, column_a: str, column_b: str) -> list[tuple[str, str]]:
    rows = db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id))
    pairs: list[tuple[str, str]] = []
    for row in rows:
        a, b = row.values.get(column_a), row.values.get(column_b)
        if not is_missing(a) and not is_missing(b):
            pairs.append((str(a), str(b)))
    return pairs


def _get_numeric_values(db: Session, dataset: Dataset, column_name: str) -> list[float]:
    """Extract valid numeric values for a column, skipping missing and non-numeric entries."""
    rows = db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id))
    values: list[float] = []
    for row in rows:
        v = row.values.get(column_name)
        if not is_missing(v) and is_numeric_value(v):
            values.append(float(v))
    return values


def _get_grouped_numeric_values(
    db: Session, dataset: Dataset, numerical_col: str, grouping_col: str
) -> dict[str, list[float]]:
    """Group numeric values by their categorical group label."""
    rows = list(db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)))
    groups: dict[str, list[float]] = {}
    for row in rows:
        group_val = row.values.get(grouping_col)
        num_val = row.values.get(numerical_col)
        if is_missing(group_val) or is_missing(num_val):
            continue
        if not is_numeric_value(num_val):
            continue
        label = str(group_val)
        groups.setdefault(label, []).append(float(num_val))
    return groups


def _get_paired_numeric_values(
    db: Session, dataset: Dataset, col1: str, col2: str
) -> tuple[list[float], list[float]]:
    """Extract paired numeric observations, performing pairwise deletion."""
    rows = list(db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id)))
    vals1: list[float] = []
    vals2: list[float] = []
    for row in rows:
        v1, v2 = row.values.get(col1), row.values.get(col2)
        if is_missing(v1) or is_missing(v2):
            continue
        if not is_numeric_value(v1) or not is_numeric_value(v2):
            continue
        vals1.append(float(v1))
        vals2.append(float(v2))
    return vals1, vals2


def _require_compatible(db: Session, dataset: Dataset, analysis_type: AnalysisType, row_variable: str, column_variable: str) -> None:
    if row_variable == column_variable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="row_variable and column_variable must be different columns.")
    validation = validate_analysis(db, dataset, analysis_type, [row_variable, column_variable])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)


# ---------------------------------------------------------------------------
# Cross-tabulation & Chi-Square  (existing, preserved)
# ---------------------------------------------------------------------------

def run_cross_tabulation(db: Session, dataset: Dataset, row_variable: str, column_variable: str) -> ContingencyTable:
    _require_compatible(db, dataset, "cross_tabulation", row_variable, column_variable)
    pairs = _get_paired_values(db, dataset, row_variable, column_variable)
    if not pairs:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"No complete data pairs are available for '{row_variable}' and '{column_variable}' (every row has a missing value in at least one of them).")
    return cross_tabulate(row_variable, column_variable, pairs)


def run_chi_square(db: Session, dataset: Dataset, row_variable: str, column_variable: str, alpha: float = 0.05) -> tuple[ChiSquareResult, AnalysisResult]:
    lock_dataset(db, dataset)
    _require_compatible(db, dataset, "chi_square_test_of_independence", row_variable, column_variable)
    pairs = _get_paired_values(db, dataset, row_variable, column_variable)
    if not pairs:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"No complete data pairs are available for '{row_variable}' and '{column_variable}' (every row has a missing value in at least one of them).")

    table = cross_tabulate(row_variable, column_variable, pairs)
    try:
        result = compute_chi_square(table, alpha=alpha)
    except ChiSquareNotApplicableError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    if not result.conditions.met:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Chi-Square's expected-frequency assumptions are not met, so the result would not be reliable: " + " ".join(result.conditions.warnings) + " Combine categories or collect more data before running this test.",
        )

    payload = {"contingency_table": asdict(table), "chi_square": asdict(result)}
    analysis_result = _save_result(db, dataset, "chi_square_test_of_independence", payload)
    return result, analysis_result


# ---------------------------------------------------------------------------
# One-sample t-test
# ---------------------------------------------------------------------------

def run_one_sample_ttest(
    db: Session, dataset: Dataset, variable: str, reference_value: float, alpha: float = 0.05,
) -> tuple[OneSampleTTestResult, AnalysisResult]:
    lock_dataset(db, dataset)
    validation = validate_analysis(db, dataset, "one_sample_ttest", [variable])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)

    values = _get_numeric_values(db, dataset, variable)
    try:
        result = compute_one_sample_ttest(variable, values, reference_value, alpha=alpha)
    except TTestError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    payload = asdict(result)
    ar = _save_result(db, dataset, "one_sample_ttest", payload)
    return result, ar


# ---------------------------------------------------------------------------
# Independent-samples t-test
# ---------------------------------------------------------------------------

def run_independent_ttest(
    db: Session, dataset: Dataset, numerical_variable: str, grouping_variable: str, alpha: float = 0.05,
) -> tuple[IndependentTTestResult, AnalysisResult]:
    lock_dataset(db, dataset)
    if numerical_variable == grouping_variable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The numerical variable and grouping variable must be different columns.")

    role_types = _get_column_types(db, dataset, [numerical_variable, grouping_variable])
    if role_types[0] != "numerical" or role_types[1] not in {"categorical", "ordinal"}:
        raise HTTPException(422, "The measurement must be numerical and the grouping variable must be categorical or ordinal.")
    validation = validate_analysis(db, dataset, "independent_ttest", [numerical_variable, grouping_variable])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)

    groups = _get_grouped_numeric_values(db, dataset, numerical_variable, grouping_variable)

    if len(groups) == 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="No valid observations found.")
    if len(groups) == 1:
        label = next(iter(groups))
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Only one group ('{label}') was found. An independent-samples t-test requires exactly 2 groups.")
    if len(groups) > 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"The grouping variable has {len(groups)} groups, but an independent-samples t-test requires exactly 2. Consider using one-way ANOVA instead.",
        )

    labels = sorted(groups.keys())
    try:
        result = compute_independent_ttest(
            numerical_variable, grouping_variable,
            labels[0], groups[labels[0]],
            labels[1], groups[labels[1]],
            alpha=alpha,
        )
    except TTestError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    payload = asdict(result)
    ar = _save_result(db, dataset, "independent_ttest", payload)
    return result, ar


# ---------------------------------------------------------------------------
# Paired-samples t-test
# ---------------------------------------------------------------------------

def run_paired_ttest(
    db: Session, dataset: Dataset, variable1: str, variable2: str, alpha: float = 0.05,
) -> tuple[PairedTTestResult, AnalysisResult]:
    lock_dataset(db, dataset)
    if variable1 == variable2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The two variables must be different columns.")

    validation = validate_analysis(db, dataset, "paired_ttest", [variable1, variable2])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)

    vals1, vals2 = _get_paired_numeric_values(db, dataset, variable1, variable2)
    try:
        result = compute_paired_ttest(variable1, variable2, vals1, vals2, alpha=alpha)
    except TTestError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    payload = asdict(result)
    ar = _save_result(db, dataset, "paired_ttest", payload)
    return result, ar


# ---------------------------------------------------------------------------
# One-way ANOVA
# ---------------------------------------------------------------------------

def run_one_way_anova(
    db: Session, dataset: Dataset, numerical_variable: str, grouping_variable: str, alpha: float = 0.05,
) -> tuple[OneWayAnovaResult, AnalysisResult]:
    lock_dataset(db, dataset)
    if numerical_variable == grouping_variable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The numerical variable and grouping variable must be different columns.")

    role_types = _get_column_types(db, dataset, [numerical_variable, grouping_variable])
    if role_types[0] != "numerical" or role_types[1] not in {"categorical", "ordinal"}:
        raise HTTPException(422, "The measurement must be numerical and the grouping variable must be categorical or ordinal.")
    validation = validate_analysis(db, dataset, "one_way_anova", [numerical_variable, grouping_variable])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)

    groups = _get_grouped_numeric_values(db, dataset, numerical_variable, grouping_variable)

    if len(groups) < 2:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Fewer than 2 groups were found. ANOVA requires at least 3 groups.")
    if len(groups) == 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Exactly 2 groups were found. Consider using an independent-samples t-test instead. One-way ANOVA requires at least 3 groups.",
        )

    try:
        result = compute_one_way_anova(numerical_variable, grouping_variable, groups, alpha=alpha)
    except AnovaError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    payload = asdict(result)
    ar = _save_result(db, dataset, "one_way_anova", payload)
    return result, ar


# ---------------------------------------------------------------------------
# Simple linear regression
# ---------------------------------------------------------------------------

def run_simple_linear_regression(
    db: Session, dataset: Dataset, predictor: str, outcome: str, alpha: float = 0.05,
) -> tuple[SimpleLinearRegressionResult, AnalysisResult]:
    lock_dataset(db, dataset)
    if predictor == outcome:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The predictor and outcome must be different columns.")

    validation = validate_analysis(db, dataset, "simple_linear_regression", [predictor, outcome])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)

    x_vals, y_vals = _get_paired_numeric_values(db, dataset, predictor, outcome)
    try:
        result = compute_simple_linear_regression(predictor, outcome, x_vals, y_vals, alpha=alpha)
    except RegressionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    payload = asdict(result)
    ar = _save_result(db, dataset, "simple_linear_regression", payload)
    return result, ar


# ---------------------------------------------------------------------------
# Multiple linear regression
# ---------------------------------------------------------------------------

def run_multiple_linear_regression(db: Session, dataset: Dataset, predictors: list[str], outcome: str, alpha: float = 0.05) -> tuple[MultipleLinearRegressionResult, AnalysisResult]:
    lock_dataset(db, dataset)
    names = [outcome, *predictors]
    if len(set(names)) != len(names):
        raise HTTPException(422, "Choose distinct predictors and a different outcome variable.")
    validation = validate_analysis(db, dataset, "multiple_linear_regression", names)
    if not validation.allowed:
        raise HTTPException(422, validation.reason)
    x_values, y_values, excluded = [], [], 0
    for row in db.scalars(select(DatasetRow).where(DatasetRow.dataset_id == dataset.id).order_by(DatasetRow.row_number)):
        values = [row.values.get(name) for name in names]
        if any(is_missing(value) or not is_numeric_value(value) for value in values):
            excluded += 1
            continue
        numeric = [float(value) for value in values]
        if not all(math.isfinite(value) for value in numeric):
            excluded += 1
            continue
        y_values.append(numeric[0])
        x_values.append(numeric[1:])
    try:
        result = compute_multiple_linear_regression(predictors, outcome, x_values, y_values, alpha, excluded)
    except RegressionError as exc:
        raise HTTPException(422, str(exc)) from None
    return result, _save_result(db, dataset, "multiple_linear_regression", asdict(result))


# Persisted result retrieval
def list_analysis_results(db: Session, dataset: Dataset, limit: int | None = None, offset: int = 0) -> list[AnalysisResult]:
    query = select(AnalysisResult).where(AnalysisResult.dataset_id == dataset.id).order_by(AnalysisResult.created_at.desc(), AnalysisResult.id).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    lock_dataset(db, dataset)
    results = list(db.scalars(query))
    fingerprint = dataset_fingerprint(db, dataset)
    for result in results:
        result.is_stale = result.result_payload.get("dataset_fingerprint") != fingerprint
    return results


def get_analysis_result(db: Session, dataset: Dataset, result_id: UUID) -> AnalysisResult:
    result = db.scalar(select(AnalysisResult).where(AnalysisResult.id == result_id, AnalysisResult.dataset_id == dataset.id))
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis result not found")
    result.is_stale = result.result_payload.get("dataset_fingerprint") != dataset_fingerprint(db, dataset)
    return result


def _save_result(db, dataset, analysis_type, payload):
    payload["dataset_fingerprint"] = dataset_fingerprint(db, dataset)
    try:
        json.dumps(payload, allow_nan=False)
    except (ValueError, OverflowError):
        raise HTTPException(422, "The calculation exceeded the supported numeric range. No result was saved.") from None
    result = AnalysisResult(dataset_id=dataset.id, analysis_type=analysis_type, result_payload=payload)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result
