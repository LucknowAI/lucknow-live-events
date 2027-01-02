from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.database import get_db
from api.core.deps import get_current_admin
from api.schemas.admin import (
    AdminEventListResponse,
    AdminEventOut,
    EventUpdate,
)
from api.schemas.event import EventDetailResponse
from api.services import admin_service


router = APIRouter()
Admin = Annotated[dict, Depends(get_current_admin)]


@router.get("", response_model=AdminEventListResponse)
async def list_all_events(
    admin: Admin,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List ALL events (including unpublished/expired) for admin review."""
    items, total = await admin_service.list_all_events(db, page=page, limit=limit, q=q)
    return AdminEventListResponse(items=items, page=page, limit=limit, total=total)


@router.put("/{event_id}", response_model=AdminEventOut)
async def update_event(
    event_id: UUID,
    payload: EventUpdate,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    """Full update of event details from admin dashboard."""
    try:
        ev = await admin_service.update_event(db, event_id, payload.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if ev is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return ev


@router.patch("/{event_id}/feature", response_model=EventDetailResponse)
async def feature_event(
    event_id: UUID,
    featured: bool = True,
    admin: Admin = None,
    db: AsyncSession = Depends(get_db),
):
    ev = await admin_service.feature_event(db, event_id, featured)
    if ev is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return ev


@router.patch("/{event_id}/cancel", response_model=EventDetailResponse)
async def cancel_event(
    event_id: UUID,
    admin: Admin = None,
    db: AsyncSession = Depends(get_db),
):
    ev = await admin_service.cancel_event(db, event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return ev


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(
    event_id: UUID,
    admin: Admin = None,
    db: AsyncSession = Depends(get_db),
):
    deleted = await admin_service.delete_event(db, event_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Event not found")
