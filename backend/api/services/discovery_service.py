from __future__ import annotations

import logging
from collections import Counter
from time import monotonic

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.event import Event
from api.models.submission import ManualSubmission
from api.schemas.discovery import PublicCommunity
from api.services.event_service import public_filter

logger = logging.getLogger(__name__)


async def list_topics_with_counts(db: AsyncSession, *, limit: int = 200) -> list[tuple[str, int]]:
    stmt = select(Event.topics_json).where(public_filter())
    rows = (await db.execute(stmt)).all()
    counts: Counter[str] = Counter()
    for (topics_json,) in rows:
        if not topics_json:
            continue
        for t in topics_json:
            if isinstance(t, str):
                name = t.strip()
                if name:
                    counts[name] += 1
    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0].lower()))
    return ordered[:limit]


async def list_communities_with_counts(
    db: AsyncSession, *, limit: int = 200
) -> list[tuple[str, int]]:
    stmt = (
        select(Event.community_name, func.count())
        .where(public_filter())
        .where(Event.community_name.is_not(None))
        .where(func.trim(Event.community_name) != "")
        .group_by(Event.community_name)
        .order_by(func.count().desc(), Event.community_name.asc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [(str(name), int(cnt)) for name, cnt in rows if name]


async def list_localities_with_counts(
    db: AsyncSession, *, limit: int = 200
) -> list[tuple[str, int]]:
    stmt = (
        select(Event.locality, func.count())
        .where(public_filter())
        .where(Event.locality.is_not(None))
        .where(func.trim(Event.locality) != "")
        .group_by(Event.locality)
        .order_by(func.count().desc(), Event.locality.asc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [(str(loc), int(cnt)) for loc, cnt in rows if loc]


_CACHE_TTL_SECONDS = 60
_approved_cache: tuple[float, list[PublicCommunity]] | None = None
_approved_generation = 0


def invalidate_approved_communities_cache() -> None:
    global _approved_cache, _approved_generation
    _approved_cache = None
    _approved_generation += 1


async def list_approved_communities(db: AsyncSession) -> list[PublicCommunity]:
    global _approved_cache
    now = monotonic()
    if _approved_cache is not None and now - _approved_cache[0] < _CACHE_TTL_SECONDS:
        return _approved_cache[1]

    generation = _approved_generation
    entries = await _load_approved_communities(db)
    # A read started before moderation must not repopulate the cache after invalidation.
    if generation == _approved_generation:
        _approved_cache = (now, entries)
    return entries


async def _load_approved_communities(db: AsyncSession) -> list[PublicCommunity]:
    """Keep approved directory entries separate from event filter counts."""
    stmt = (
        select(
            ManualSubmission.community_name,
            ManualSubmission.community_url,
            ManualSubmission.community_description,
        )
        .where(
            ManualSubmission.submission_type == "community", ManualSubmission.status == "approved"
        )
        .order_by(ManualSubmission.created_at, ManualSubmission.id)
    )
    entries = []
    names: set[str] = set()
    urls: set[str] = set()
    for name, url, description in await db.execute(stmt):
        name = " ".join((name or "").split())
        if not name or name.casefold() in names:
            continue
        try:
            entry = PublicCommunity(name=name, url=url, description=description)
        except ValidationError:
            logger.warning("Skipping approved community %r with an invalid link", name)
            continue
        if entry.url.username or entry.url.password:
            logger.warning("Skipping approved community %r with credentials in its link", name)
            continue
        key = str(entry.url).split("://", 1)[1].rstrip("/")
        if key in urls:
            continue
        names.add(name.casefold())
        urls.add(key)
        entries.append(entry)
    return entries
