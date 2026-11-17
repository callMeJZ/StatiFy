"""Small owner-scoped aggregates; dashboard does not download every saved payload."""
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.models import Dataset, AnalysisResult, Report, User

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    datasets, rows = db.execute(select(func.count(Dataset.id), func.coalesce(func.sum(Dataset.row_count), 0)).where(Dataset.owner_id == user.id)).one()
    usage = dict(db.execute(select(AnalysisResult.analysis_type, func.count()).join(Dataset).where(Dataset.owner_id == user.id).group_by(AnalysisResult.analysis_type)).all())
    reports = db.scalar(select(func.count()).select_from(Report).join(Dataset).where(Dataset.owner_id == user.id)) or 0
    return {"dataset_count": datasets, "row_count": rows, "analysis_count": sum(usage.values()), "report_count": reports, "analysis_usage": usage}
