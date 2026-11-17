"""Temporary, unauthenticated analysis using the existing StatiFy services.

Each request creates an isolated in-memory database. No guest dataset, result,
or report is written to the configured application database or filesystem.
"""

import json
from contextlib import contextmanager
from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analysis import service as analysis_service
from app.analysis.registry import evaluate_all_analyses
from app.data_processing.parsing import DatasetParseError, ParsedTable, parse_upload
from app.data_processing.type_detection import VariableType, detect_column_types
from app.data_processing.validation import summarize_dataset
from app.datasets import service as dataset_service
from app.db.base import Base
from app.models import User
from app.statistics.service import compute_dataset_descriptive_statistics

router = APIRouter(prefix="/guest", tags=["guest analysis"])

MAX_GUEST_FILE_BYTES = 2_000_000
MAX_GUEST_ROWS = 2_000
MAX_GUEST_COLUMNS = 50

GuestMethod = Literal[
    "descriptive", "cross_tabulation", "chi_square_test_of_independence",
    "one_sample_ttest", "independent_ttest", "paired_ttest",
    "one_way_anova", "simple_linear_regression",
    "multiple_linear_regression",
]


class GuestOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    column_types: dict[str, VariableType] = Field(default_factory=dict)


class RecommendationOptions(GuestOptions):
    variables: list[str] = Field(min_length=1, max_length=11)


class AnalysisOptions(GuestOptions):
    method: GuestMethod
    selections: dict[str, str | list[str]] = Field(default_factory=dict)
    alpha: float = Field(default=0.05, gt=0, lt=1)
    reference_value: float | None = Field(default=None, allow_inf_nan=False)


def _options(raw: str | None, model: type[GuestOptions]) -> GuestOptions:
    try:
        return model.model_validate(json.loads(raw) if raw else {})
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid analysis options: {exc}") from None


async def _table(file: UploadFile) -> tuple[ParsedTable, str]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Choose a CSV or Excel file.")
    content = await file.read(MAX_GUEST_FILE_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_GUEST_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Guest files must be 2 MB or smaller.")
    try:
        table, source_type = await run_in_threadpool(parse_upload, file.filename, content, max_rows=MAX_GUEST_ROWS, max_columns=MAX_GUEST_COLUMNS, max_cells=100_000, max_expanded_bytes=10_000_000)
    except DatasetParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    if len(table.rows) > MAX_GUEST_ROWS or len(table.column_names) > MAX_GUEST_COLUMNS:
        raise HTTPException(status_code=413, detail="Guest analysis supports up to 2,000 rows and 50 columns. Sign in for larger datasets.")
    return table, source_type


def _types(table: ParsedTable, overrides: dict[str, VariableType]) -> dict[str, VariableType]:
    unknown = set(overrides) - set(table.column_names)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    return {**detect_column_types(table.column_names, table.rows), **overrides}


@contextmanager
def _temporary_dataset(table: ParsedTable, source_type: str, name: str, types: dict[str, VariableType]):
    engine = create_engine("sqlite+pysqlite:///:memory:", poolclass=StaticPool, connect_args={"check_same_thread": False})
    try:
        Base.metadata.create_all(engine)
        with Session(engine, autoflush=False, expire_on_commit=False) as db:
            owner = User(supabase_user_id="temporary-guest")
            db.add(owner)
            db.commit()
            dataset = dataset_service.create_dataset_from_table(db, owner, name, source_type, table.column_names, table.rows, column_types=types)
            yield db, dataset
    finally:
        engine.dispose()


@router.post("/preview")
async def preview(file: Annotated[UploadFile, File()], options: Annotated[str | None, Form()] = None) -> dict:
    table, source_type = await _table(file)
    parsed = _options(options, GuestOptions)
    return await run_in_threadpool(_preview_table, table, source_type, file.filename, parsed)


def _preview_table(table, source_type, filename, parsed):
    types = _types(table, parsed.column_types)
    quality = summarize_dataset([(name, types[name]) for name in table.column_names], table.rows)
    return {
        "name": filename,
        "source_type": source_type,
        "row_count": len(table.rows),
        "column_count": len(table.column_names),
        "columns": [{"name": name, "position": position, "variable_type": types[name]} for position, name in enumerate(table.column_names)],
        "rows": [{"row_number": index, "values": row} for index, row in enumerate(table.rows[:20], start=1)],
        "summary": asdict(quality),
    }


@router.post("/recommendations")
async def recommendations(file: Annotated[UploadFile, File()], options: Annotated[str, Form()]) -> list[dict]:
    table, _ = await _table(file)
    parsed = _options(options, RecommendationOptions)
    return await run_in_threadpool(_recommend_table, table, parsed)


def _recommend_table(table, parsed):
    types = _types(table, parsed.column_types)
    unknown = set(parsed.variables) - set(table.column_names)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown column(s): {', '.join(sorted(unknown))}")
    if len(set(parsed.variables)) != len(parsed.variables):
        raise HTTPException(status_code=400, detail="Choose different variables for recommendations.")
    return [asdict(item) for item in evaluate_all_analyses([types[name] for name in parsed.variables])]


def _selected(options: AnalysisOptions, key: str, names: list[str]) -> str:
    value = options.selections.get(key, "")
    if not isinstance(value, str) or not value or value not in names:
        raise HTTPException(status_code=400, detail=f"Choose a valid {key.replace('_', ' ')}.")
    return value


@router.post("/analyze")
async def analyze(file: Annotated[UploadFile, File()], options: Annotated[str, Form()]) -> dict:
    table, source_type = await _table(file)
    parsed = _options(options, AnalysisOptions)
    return await run_in_threadpool(_analyze_table, table, source_type, file.filename or "Guest dataset", parsed)


def _analyze_table(table, source_type, name, parsed):
    types = _types(table, parsed.column_types)
    names = table.column_names
    with _temporary_dataset(table, source_type, name, types) as (db, dataset):
        method = parsed.method
        if method == "descriptive":
            return {"method": method, "data": [asdict(item) for item in compute_dataset_descriptive_statistics(db, dataset)]}
        if method == "cross_tabulation":
            result = analysis_service.run_cross_tabulation(db, dataset, _selected(parsed, "row_variable", names), _selected(parsed, "column_variable", names))
            return {"method": method, "data": asdict(result)}
        if method == "chi_square_test_of_independence":
            result, saved = analysis_service.run_chi_square(db, dataset, _selected(parsed, "row_variable", names), _selected(parsed, "column_variable", names), alpha=parsed.alpha)
            return {"method": method, "data": {**asdict(result), "contingency_table": saved.result_payload["contingency_table"], "analysis_result_id": str(saved.id)}}
        if method == "one_sample_ttest":
            if parsed.reference_value is None:
                raise HTTPException(status_code=400, detail="Enter a reference value for the one-sample t-test.")
            result, saved = analysis_service.run_one_sample_ttest(db, dataset, _selected(parsed, "variable", names), parsed.reference_value, alpha=parsed.alpha)
        elif method == "independent_ttest":
            result, saved = analysis_service.run_independent_ttest(db, dataset, _selected(parsed, "numerical_variable", names), _selected(parsed, "grouping_variable", names), alpha=parsed.alpha)
        elif method == "paired_ttest":
            result, saved = analysis_service.run_paired_ttest(db, dataset, _selected(parsed, "variable1", names), _selected(parsed, "variable2", names), alpha=parsed.alpha)
        elif method == "one_way_anova":
            result, saved = analysis_service.run_one_way_anova(db, dataset, _selected(parsed, "numerical_variable", names), _selected(parsed, "grouping_variable", names), alpha=parsed.alpha)
        elif method == "multiple_linear_regression":
            predictors = parsed.selections.get("predictors", [])
            if not isinstance(predictors, list) or not 2 <= len(predictors) <= 10 or any(name not in names for name in predictors):
                raise HTTPException(422, "Choose 2–10 valid numerical predictors.")
            result, saved = analysis_service.run_multiple_linear_regression(db, dataset, predictors, _selected(parsed, "outcome", names), alpha=parsed.alpha)
        else:
            result, saved = analysis_service.run_simple_linear_regression(db, dataset, _selected(parsed, "predictor", names), _selected(parsed, "outcome", names), alpha=parsed.alpha)
        return {"method": method, "data": {**asdict(result), "analysis_result_id": str(saved.id)}}
