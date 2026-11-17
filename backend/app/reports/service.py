from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.analysis.service import get_analysis_result, list_analysis_results
from app.datasets.service import get_dataset_summary
from app.models import Dataset, Report, AnalysisResult
from app.reports.pdf_builder import ReportAnalysisEntry, build_analysis_result_pdf, build_report_pdf
from app.statistics.service import compute_dataset_descriptive_statistics
from app.datasets.snapshot import lock_dataset, dataset_fingerprint
from app.config import get_settings


def _report_path(reports_dir: Path, report_id: UUID) -> Path:
    return reports_dir / f"{report_id}.pdf"


def export_analysis_result_pdf(db: Session, dataset: Dataset, result_id: UUID) -> bytes:
    lock_dataset(db, dataset)
    result = get_analysis_result(db, dataset, result_id)
    entry = ReportAnalysisEntry(str(result.id), result.analysis_type, result.created_at, result.result_payload)
    try:
        return build_analysis_result_pdf(dataset.name, str(dataset.id), entry, datetime.now(timezone.utc), historical=result.is_stale)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


def generate_report(db: Session, dataset: Dataset, reports_dir: Path, name: str | None = None, analysis_result_ids: list[UUID] | None = None) -> Report:
    """
    Build and persist a new PDF report for `dataset`.

    Pulls dataset summary, descriptive statistics, and analysis results from the services
    that already compute them (app.datasets.service, app.statistics.service,
    app.analysis.service) rather than recalculating anything here, per the spec's
    requirement that reports reuse the backend's own results.
    """
    lock_dataset(db, dataset)
    fingerprint = dataset_fingerprint(db, dataset)
    quality_summary = get_dataset_summary(db, dataset)
    descriptive_stats = compute_dataset_descriptive_statistics(db, dataset)

    omitted_count = 0
    if analysis_result_ids is None:
        total = db.scalar(select(func.count()).select_from(AnalysisResult).where(AnalysisResult.dataset_id == dataset.id)) or 0
        omitted_count = max(0, total - 100)
        analysis_results = list_analysis_results(db, dataset, limit=100)
    else:
        if len(analysis_result_ids) > 100:
            raise HTTPException(413, "A PDF can include at most 100 saved analyses.")
        analysis_results = [get_analysis_result(db, dataset, result_id) for result_id in analysis_result_ids]

    stale_count = sum(result.is_stale for result in analysis_results)
    if analysis_result_ids is not None and stale_count:
        raise HTTPException(422, "Selected results belong to older or unknown dataset versions. Run those analyses again before reporting.")
    analysis_results = [result for result in analysis_results if not result.is_stale]

    entries = [ReportAnalysisEntry(id=str(r.id), analysis_type=r.analysis_type, created_at=r.created_at, result_payload=r.result_payload) for r in analysis_results]

    generated_at = datetime.now(timezone.utc)
    pdf_bytes = build_report_pdf(
        dataset_name=dataset.name,
        dataset_id=str(dataset.id),
        source_type=dataset.source_type,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        generated_at=generated_at,
        quality_summary=quality_summary,
        descriptive_stats=descriptive_stats,
        analysis_results=entries,
        dataset_fingerprint=fingerprint,
        stale_analysis_count=stale_count,
        omitted_analysis_count=omitted_count,
    )

    report_id = uuid4()
    file_path = None
    temporary_path = None
    report = Report(id=report_id, dataset_id=dataset.id, name=name or f"{dataset.name} report")
    try:
        if get_settings().report_storage == "database":
            # bytea travels with database backups and works across API instances.
            report.content = pdf_bytes
        else:
            reports_dir.mkdir(parents=True, exist_ok=True)
            file_path = _report_path(reports_dir.resolve(), report_id)
            temporary_path = file_path.with_suffix(".tmp")
            temporary_path.write_bytes(pdf_bytes)
            temporary_path.replace(file_path)
            report.storage_path = str(file_path)
        db.add(report)
        db.commit()
    except Exception:
        db.rollback()
        for path in (temporary_path, file_path):
            if path is not None:
                path.unlink(missing_ok=True)
        raise
    db.refresh(report)
    return report


def list_reports(db: Session, dataset: Dataset, limit: int = 100, offset: int = 0) -> list[Report]:
    return list(db.scalars(select(Report).where(Report.dataset_id == dataset.id).order_by(Report.created_at.desc(), Report.id).limit(limit).offset(offset)))


def get_report(db: Session, dataset: Dataset, report_id: UUID) -> Report:
    report = db.scalar(select(Report).where(Report.id == report_id, Report.dataset_id == dataset.id))
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


def get_report_file_path(report: Report) -> Path:
    if not report.storage_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This report has no stored file.")
    path = resolve_report_path(report.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="The report file is missing from storage.")
    return path


def delete_report(db: Session, dataset: Dataset, report: Report) -> None:
    lock_dataset(db, dataset)
    delete_with_report_files(db, lambda: db.delete(report), [report])


def resolve_report_path(storage_path: str) -> Path:
    path = Path(storage_path)
    return path if path.is_absolute() else Path(__file__).resolve().parents[2] / path


def remove_report_file(report: Report) -> None:
    if report.storage_path:
        resolve_report_path(report.storage_path).unlink(missing_ok=True)


def delete_with_report_files(db: Session, delete_records, reports: list[Report]) -> None:
    """Restore legacy files on DB failure; new database PDFs delete atomically."""
    staged = []
    committed = False
    try:
        for report in reports:
            if report.storage_path:
                path = resolve_report_path(report.storage_path)
                if path.exists():
                    temporary = path.with_name(path.name + ".deleting-" + str(uuid4()))
                    path.rename(temporary)
                    staged.append((path, temporary))
        delete_records()
        db.commit()
        committed = True
    except Exception:
        db.rollback()
        for path, temporary in reversed(staged):
            if temporary.exists():
                temporary.rename(path)
        raise
    finally:
        if committed:
            for _, temporary in staged:
                temporary.unlink(missing_ok=True)
