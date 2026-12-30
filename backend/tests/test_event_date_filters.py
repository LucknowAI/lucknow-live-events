from datetime import UTC, date, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.event import Event
from api.services.event_service import _ist_day_end_utc, _ist_day_start_utc


def test_ist_day_boundaries_convert_to_utc():
    assert _ist_day_start_utc(date(2026, 12, 31)) == datetime(2026, 12, 30, 18, 30, tzinfo=UTC)
    assert _ist_day_end_utc(date(2026, 12, 31)) == datetime(
        2026, 12, 31, 18, 29, 59, 999999, tzinfo=UTC
    )


async def test_events_date_filter_uses_ist_day_boundaries(
    client: AsyncClient, db_session: AsyncSession
):
    published_at = datetime(2026, 12, 1, tzinfo=UTC)
    early_ist = Event(
        slug="early-ist-event",
        title="Early IST Event",
        # 2026-12-31 00:30 IST == 2026-12-30 19:00 UTC
        start_at=datetime(2026, 12, 30, 19, 0, tzinfo=UTC),
        published_at=published_at,
        canonical_url="https://example.org/early-ist-event",
    )
    late_ist = Event(
        slug="late-ist-event",
        title="Late IST Event",
        # 2026-12-31 23:30 IST == 2026-12-31 18:00 UTC
        start_at=datetime(2026, 12, 31, 18, 0, tzinfo=UTC),
        published_at=published_at,
        canonical_url="https://example.org/late-ist-event",
    )
    next_day_ist = Event(
        slug="next-day-ist-event",
        title="Next Day IST Event",
        # 2027-01-01 00:30 IST == 2026-12-31 19:00 UTC
        start_at=datetime(2026, 12, 31, 19, 0, tzinfo=UTC),
        published_at=published_at,
        canonical_url="https://example.org/next-day-ist-event",
    )
    db_session.add_all([early_ist, late_ist, next_day_ist])
    await db_session.commit()

    res_dec_31 = await client.get(
        "/api/v1/events", params={"start_date": "2026-12-31", "end_date": "2026-12-31"}
    )
    assert res_dec_31.status_code == 200
    assert [item["slug"] for item in res_dec_31.json()["items"]] == [
        "early-ist-event",
        "late-ist-event",
    ]

    res_dec_30 = await client.get(
        "/api/v1/events", params={"start_date": "2026-12-30", "end_date": "2026-12-30"}
    )
    assert res_dec_30.status_code == 200
    assert [item["slug"] for item in res_dec_30.json()["items"]] == []
