from __future__ import annotations

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.database import get_db
from api.core.deps import get_current_admin
from api.schemas.admin import EventSubmissionOut
from api.services import admin_service, discovery_service


router = APIRouter()
Admin = Annotated[dict, Depends(get_current_admin)]


# ─── Event link submissions ───────────────────────────────────────────────────


@router.get("/submissions", response_model=list[EventSubmissionOut])
async def list_event_submissions(admin: Admin, db: AsyncSession = Depends(get_db)):
    """Pending event links submitted by the public."""
    return await admin_service.list_pending_event_submissions(db)


@router.post("/submissions/{submission_id}/review", response_model=dict)
async def review_event_submission(
    submission_id: UUID,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    result = await admin_service.resolve_event_submission(db, submission_id, "reviewed")
    if result is None:
        raise HTTPException(status_code=404, detail="Event submission not found")
    return result


@router.post("/submissions/{submission_id}/reject", response_model=dict)
async def reject_event_submission(
    submission_id: UUID,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    result = await admin_service.resolve_event_submission(db, submission_id, "rejected")
    if result is None:
        raise HTTPException(status_code=404, detail="Event submission not found")
    return result


# ─── Community Submissions ────────────────────────────────────────────────────


class CommunitySubmissionOut(BaseModel):
    id: str
    community_name: str | None
    community_url: str | None
    community_description: str | None
    submitter_name: str | None
    submitter_email: str | None
    notes: str | None
    status: str
    created_at: Any  # datetime


class CommunitySubmissionCreate(BaseModel):
    community_name: str
    community_url: str
    community_description: str | None = None
    submitter_name: str | None = None
    submitter_email: str | None = None
    notes: str | None = None


@router.get("/communities", response_model=list[CommunitySubmissionOut])
async def list_community_submissions(
    admin: Admin,
    status: Literal["pending", "approved", "rejected"] = "pending",
    db: AsyncSession = Depends(get_db),
):
    """List community link submissions pending admin review."""
    return await admin_service.list_community_submissions(db, status=status)


@router.post("/communities", response_model=dict, status_code=201)
async def create_community_submission(
    body: CommunitySubmissionCreate,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    """Admin: manually add a community submission for review."""
    return await admin_service.create_community_submission(db, body.model_dump())


@router.post("/communities/{submission_id}/approve", response_model=dict)
async def approve_community(
    submission_id: UUID,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    result = await admin_service.resolve_community_submission(db, submission_id, "approved")
    if result is None:
        raise HTTPException(status_code=404, detail="Community submission not found")
    discovery_service.invalidate_approved_communities_cache()
    return result


@router.post("/communities/{submission_id}/reject", response_model=dict)
async def reject_community(
    submission_id: UUID,
    admin: Admin,
    db: AsyncSession = Depends(get_db),
):
    result = await admin_service.resolve_community_submission(db, submission_id, "rejected")
    if result is None:
        raise HTTPException(status_code=404, detail="Community submission not found")
    discovery_service.invalidate_approved_communities_cache()
    return result
