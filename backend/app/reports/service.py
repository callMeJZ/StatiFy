from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.service import get_analysis_result, list_analysis_results
from app.datasets.service import get_dataset_summary
from app.models import Dataset, Report
from app.reports.pdf_builder import ReportAnalysisEntry, build_report_pdf
from app.statistics.service import compute_dataset_descriptive_statistics


def _report_path(reports_dir: Path, report_id: UUID) -> Path:
    return reports_dir / f"{report_id}.pdf"


def generate_report(db: Session, dataset: Dataset, reports_dir: Path, name: str | None = None, analysis_result_ids: list[UUID] | None = None) -> Report:
    """
    Build and persist a new PDF report for `dataset`.

    Pulls dataset summary, descriptive statistics, and analysis results from the services
    that already compute them (app.datasets.service, app.statistics.service,
    app.analysis.service) rather than recalculating anything here, per the spec's
    requirement that reports reuse the backend's own results.
    """
    quality_summary = get_dataset_summary(db, dataset)
    descriptive_stats = compute_dataset_descriptive_statistics(db, dataset)

    if analysis_result_ids is None:
        analysis_results = list_analysis_results(db, dataset)
    else:
        analysis_results = [get_analysis_result(db, dataset, result_id) for result_id in analysis_result_ids]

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
    )

    report_id = uuid4()
    reports_dir.mkdir(parents=True, exist_ok=True)
    file_path = _report_path(reports_dir, report_id)
    file_path.write_bytes(pdf_bytes)

    report = Report(id=report_id, dataset_id=dataset.id, name=name or f"{dataset.name} report", storage_path=str(file_path))
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_reports(db: Session, dataset: Dataset) -> list[Report]:
    return list(db.scalars(select(Report).where(Report.dataset_id == dataset.id).order_by(Report.created_at.desc())))


def get_report(db: Session, dataset: Dataset, report_id: UUID) -> Report:
    report = db.scalar(select(Report).where(Report.id == report_id, Report.dataset_id == dataset.id))
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


def get_report_file_path(report: Report) -> Path:
    if not report.storage_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This report has no stored file.")
    path = Path(report.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="The report file is missing from storage.")
    return path


def delete_report(db: Session, dataset: Dataset, report: Report) -> None:
    if report.storage_path:
        path = Path(report.storage_path)
        if path.exists():
            path.unlink()
    db.delete(report)
    db.commit()
