from datetime import UTC, datetime, timedelta

import pytest

from api.core.deps import get_current_admin
from api.main import app
from api.models.event import Event


@pytest.fixture
async def event(db_session, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_admin, lambda: {"role": "admin"})
    now = datetime.now(UTC)
    event = Event(
        title="Meetup",
        slug="meetup",
        canonical_url="https://example.org/meetup",
        start_at=now + timedelta(days=1),
        published_at=now,
        venue_name="Hall A",
        topics_json=["python"],
    )
    db_session.add(event)
    await db_session.commit()
    return event


async def test_consecutive_admin_edits_preserve_venue(client, db_session, event):
    path = f"/api/v1/admin/events/{event.id}"
    first = await client.put(path, json={"title": "Updated meetup"})
    assert first.status_code == 200

    # Mission Control reopens the PUT response as a list row without refetching it.
    row = first.json()
    second = await client.put(
        path, json={"title": "Final title", "venue_name": row.get("venue_name") or ""}
    )
    assert second.status_code == 200
    await db_session.refresh(event)
    assert event.title == "Final title"
    assert event.venue_name == "Hall A"
    assert row["topics_json"] == ["python"]


async def test_venue_change_matches_admin_list_and_preserves_public_field(client, event):
    response = await client.put(f"/api/v1/admin/events/{event.id}", json={"venue_name": "Hall B"})
    assert response.status_code == 200
    assert response.json()["venue_name"] == "Hall B"

    listing = await client.get("/api/v1/admin/events")
    assert listing.status_code == 200
    assert listing.json()["items"] == [response.json()]

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert public.status_code == 200
    assert public.json()["venue"] == "Hall B"
    assert "venue_name" not in public.json()
