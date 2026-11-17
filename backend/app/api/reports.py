from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.auth.authorization import get_owned_dataset
from app.config import Settings, get_settings
from app.db.session import get_db
from app.models import Dataset
from app.reports import service
from app.schemas.reports import GenerateReportRequest, ReportResponse

router = APIRouter(prefix="/datasets/{dataset_id}/reports", tags=["reports"])

DbSession = Annotated[Session, Depends(get_db)]
OwnedDataset = Annotated[Dataset, Depends(get_owned_dataset)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.post("", response_model=ReportResponse, status_code=201)
def generate_report(dataset_id: UUID, payload: GenerateReportRequest, dataset: OwnedDataset, db: DbSession, settings: AppSettings) -> ReportResponse:
    report = service.generate_report(db, dataset, settings.reports_directory, name=payload.name, analysis_result_ids=payload.analysis_result_ids)
    return ReportResponse.model_validate(report)


@router.get("", response_model=list[ReportResponse])
def list_reports(dataset_id: UUID, dataset: OwnedDataset, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 100, offset: Annotated[int, Query(ge=0)] = 0) -> list[ReportResponse]:
    return [ReportResponse.model_validate(r) for r in service.list_reports(db, dataset, limit=limit, offset=offset)]


@router.get("/{report_id}", response_model=ReportResponse)
def get_report(dataset_id: UUID, report_id: UUID, dataset: OwnedDataset, db: DbSession) -> ReportResponse:
    return ReportResponse.model_validate(service.get_report(db, dataset, report_id))


@router.get("/{report_id}/download")
def download_report(dataset_id: UUID, report_id: UUID, dataset: OwnedDataset, db: DbSession):
    report = service.get_report(db, dataset, report_id)
    filename = report.name if report.name.lower().endswith(".pdf") else f"{report.name}.pdf"
    if report.content is not None:
        from urllib.parse import quote
        return Response(report.content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}"})
    path = service.get_report_file_path(report)
    return FileResponse(path, media_type="application/pdf", filename=filename)


@router.delete("/{report_id}", status_code=204)
def delete_report(dataset_id: UUID, report_id: UUID, dataset: OwnedDataset, db: DbSession) -> None:
    report = service.get_report(db, dataset, report_id)
    service.delete_report(db, dataset, report)
