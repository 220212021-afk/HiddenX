from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.social import SearchOut, TrendingOut
from app.services import discovery_service

router = APIRouter(tags=["discovery"])

depends_db = Depends(get_db)


@router.get("/trending", response_model=TrendingOut)
async def read_trending(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = depends_db,
):
    return await discovery_service.trending(db, limit, offset)


@router.get("/search", response_model=SearchOut)
async def search_posts(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = depends_db,
):
    return await discovery_service.search(db, q, limit, offset)
