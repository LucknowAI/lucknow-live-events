from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.database import get_db
from api.schemas.discovery import FacetItem, FacetsListResponse, PublicCommunity
from api.services import discovery_service

router = APIRouter()
Database = Annotated[AsyncSession, Depends(get_db)]


@router.get("/topics", response_model=FacetsListResponse)
async def list_topics(
    db: Database,
    limit: int = Query(200, ge=1, le=500),
):
    rows = await discovery_service.list_topics_with_counts(db, limit=limit)
    return FacetsListResponse(items=[FacetItem(name=n, count=c) for n, c in rows])


@router.get("/communities", response_model=FacetsListResponse)
async def list_communities(
    db: Database,
    limit: int = Query(200, ge=1, le=500),
):
    rows = await discovery_service.list_communities_with_counts(db, limit=limit)
    return FacetsListResponse(items=[FacetItem(name=n, count=c) for n, c in rows])


@router.get("/localities", response_model=FacetsListResponse)
async def list_localities(
    db: Database,
    limit: int = Query(200, ge=1, le=500),
):
    rows = await discovery_service.list_localities_with_counts(db, limit=limit)
    return FacetsListResponse(items=[FacetItem(name=n, count=c) for n, c in rows])


@router.get("/communities/approved", response_model=list[PublicCommunity])
async def approved_communities(db: Database):
    return await discovery_service.list_approved_communities(db)
