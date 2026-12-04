from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_moderator
from app.db.session import get_db
from app.models.report import ReportStatus
from app.models.user import User
from app.schemas.social import ReportModerationIn, ReportOut, ReportPageOut
from app.services import report_service

router = APIRouter(prefix="/admin", tags=["moderation"])


@router.get("/reports", response_model=ReportPageOut)
async def list_reports(
    status: ReportStatus | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    moderator: User = Depends(get_moderator),
):
    return await report_service.list_reports(db, status, limit, offset)


@router.patch("/reports/{report_id}", response_model=ReportOut)
async def moderate_report(
    report_id: int,
    data: ReportModerationIn,
    db: AsyncSession = Depends(get_db),
    moderator: User = Depends(get_moderator),
):
    return await report_service.moderate_report(
        db, moderator, report_id, data
    )
