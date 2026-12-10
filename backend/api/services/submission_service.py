from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from api.models.submission import ManualSubmission


async def create_submission(
    db: AsyncSession,
    *,
    event_url: str,
    submitter_name: str | None,
    submitter_email: str | None,
    notes: str | None,
) -> ManualSubmission:
    submission = ManualSubmission(
        event_url=event_url,
        submitter_name=submitter_name,
        submitter_email=submitter_email,
        notes=notes,
        status="pending",
    )
    db.add(submission)
    # Stored for admin review only; nothing processes it yet.
    await db.commit()
    await db.refresh(submission)
    return submission


async def create_community_submission(
    db: AsyncSession,
    *,
    community_name: str,
    community_url: str,
    community_description: str | None = None,
    submitter_name: str | None = None,
    submitter_email: str | None = None,
    notes: str | None = None,
) -> ManualSubmission:
    submission = ManualSubmission(
        submission_type="community",
        community_name=community_name,
        community_url=community_url,
        community_description=community_description,
        submitter_name=submitter_name,
        submitter_email=submitter_email,
        notes=notes,
        status="pending",
    )
    db.add(submission)
    await db.commit()
    await db.refresh(submission)
    return submission
