from dataclasses import asdict
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.chi_square import ChiSquareNotApplicableError, ChiSquareResult, compute_chi_square
from app.analysis.cross_tabulation import ContingencyTable, cross_tabulate
from app.analysis.registry import AnalysisType, AnalysisValidation, evaluate_all_analyses, validate_compatibility
from app.data_processing.validation import is_missing
from app.models import AnalysisResult, Dataset, DatasetColumn, DatasetRow


def _get_column_types(db: Session, dataset: Dataset, names: list[str]) -> list:
    columns = {c.name: c for c in db.scalars(select(DatasetColumn).where(DatasetColumn.dataset_id == dataset.id))}
    unknown = set(names) - set(columns)
    if unknown:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    return [columns[name].variable_type for name in names]


def recommend_analyses(db: Session, dataset: Dataset, variable_names: list[str]) -> list[AnalysisValidation]:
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


def _require_compatible(db: Session, dataset: Dataset, analysis_type: AnalysisType, row_variable: str, column_variable: str) -> None:
    if row_variable == column_variable:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="row_variable and column_variable must be different columns.")
    validation = validate_analysis(db, dataset, analysis_type, [row_variable, column_variable])
    if not validation.allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=validation.reason)


def run_cross_tabulation(db: Session, dataset: Dataset, row_variable: str, column_variable: str) -> ContingencyTable:
    _require_compatible(db, dataset, "cross_tabulation", row_variable, column_variable)
    pairs = _get_paired_values(db, dataset, row_variable, column_variable)
    if not pairs:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"No complete data pairs are available for '{row_variable}' and '{column_variable}' (every row has a missing value in at least one of them).")
    return cross_tabulate(row_variable, column_variable, pairs)


def run_chi_square(db: Session, dataset: Dataset, row_variable: str, column_variable: str, alpha: float = 0.05, force: bool = False) -> tuple[ChiSquareResult, AnalysisResult]:
    _require_compatible(db, dataset, "chi_square_test_of_independence", row_variable, column_variable)
    pairs = _get_paired_values(db, dataset, row_variable, column_variable)
    if not pairs:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"No complete data pairs are available for '{row_variable}' and '{column_variable}' (every row has a missing value in at least one of them).")

    table = cross_tabulate(row_variable, column_variable, pairs)
    try:
        result = compute_chi_square(table, alpha=alpha)
    except ChiSquareNotApplicableError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    if not result.conditions.met and not force:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Chi-Square's expected-frequency assumptions are not met, so the result would not be reliable: " + " ".join(result.conditions.warnings) + " Combine categories or collect more data, or resubmit with force=true to run it anyway and receive the same warnings alongside the result.",
        )

    payload = {"contingency_table": asdict(table), "chi_square": asdict(result)}
    analysis_result = AnalysisResult(dataset_id=dataset.id, analysis_type="chi_square_test_of_independence", result_payload=payload)
    db.add(analysis_result)
    db.commit()
    db.refresh(analysis_result)
    return result, analysis_result


def list_analysis_results(db: Session, dataset: Dataset) -> list[AnalysisResult]:
    return list(db.scalars(select(AnalysisResult).where(AnalysisResult.dataset_id == dataset.id).order_by(AnalysisResult.created_at.desc())))


def get_analysis_result(db: Session, dataset: Dataset, result_id: UUID) -> AnalysisResult:
    result = db.scalar(select(AnalysisResult).where(AnalysisResult.id == result_id, AnalysisResult.dataset_id == dataset.id))
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis result not found")
    return result
