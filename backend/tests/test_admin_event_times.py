from datetime import UTC, datetime

import pytest

from api.core.deps import get_current_admin
from api.main import app
from api.models.event import Event


@pytest.fixture
async def event(db_session, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_admin, lambda: {"role": "admin"})
    event = Event(
        title="Meetup",
        slug="meetup",
        canonical_url="https://example.org/meetup",
        start_at=datetime(2030, 1, 1, 10, tzinfo=UTC),
        end_at=datetime(2030, 1, 1, 12, tzinfo=UTC),
    )
    db_session.add(event)
    await db_session.commit()
    return event


@pytest.mark.parametrize(
    "times",
    [
        {"start_at": "2030-01-01T13:00:00Z"},
        {"end_at": "2030-01-01T15:00:00+05:30"},  # 09:30 UTC
        {"start_at": "2030-01-01T11:30:00Z", "end_at": "2030-01-01T11:00:00Z"},
        {"start_at": "2030-01-01T11:00:00"},
    ],
)
async def test_invalid_times_reject_entire_edit(client, db_session, event, times):
    before = event.start_at, event.end_at, event.title, event.updated_at
    response = await client.put(
        f"/api/v1/admin/events/{event.id}", json={"title": "Changed", **times}
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    await db_session.refresh(event)
    assert (event.start_at, event.end_at, event.title, event.updated_at) == before


async def test_reschedule_both_times_and_allow_equal_instants(client, db_session, event):
    path = f"/api/v1/admin/events/{event.id}"
    response = await client.put(
        path, json={"start_at": "2030-01-01T19:30:00+05:30", "end_at": "2030-01-01T15:00:00Z"}
    )
    assert response.status_code == 200
    response = await client.put(path, json={"end_at": "2030-01-01T14:00:00Z"})
    assert response.status_code == 200
    await db_session.refresh(event)
    assert event.start_at == event.end_at == datetime(2030, 1, 1, 14, tzinfo=UTC)


async def test_move_start_without_an_end(client, db_session, event):
    event.end_at = None
    await db_session.commit()
    response = await client.put(
        f"/api/v1/admin/events/{event.id}", json={"start_at": "2030-01-02T10:00:00Z"}
    )
    assert response.status_code == 200
    await db_session.refresh(event)
    assert event.start_at == datetime(2030, 1, 2, 10, tzinfo=UTC)
    assert event.end_at is None


@pytest.mark.parametrize("hour", [None, 13])
async def test_clear_end_alone_or_while_moving_start_past_old_end(client, db_session, event, hour):
    payload = {"end_at": None}
    expected_start = event.start_at
    if hour is not None:
        expected_start = event.start_at.replace(hour=hour)
        payload["start_at"] = expected_start.isoformat()

    response = await client.put(f"/api/v1/admin/events/{event.id}", json=payload)
    assert response.status_code == 200
    assert response.json()["end_at"] is None
    await db_session.refresh(event)
    assert event.end_at is None
    assert event.start_at == expected_start


async def test_omitted_end_is_preserved_and_other_nulls_are_ignored(client, db_session, event):
    before = event.start_at, event.end_at
    response = await client.put(
        f"/api/v1/admin/events/{event.id}", json={"title": "Updated", "start_at": None}
    )
    assert response.status_code == 200
    await db_session.refresh(event)
    assert event.title == "Updated"
    assert (event.start_at, event.end_at) == before
