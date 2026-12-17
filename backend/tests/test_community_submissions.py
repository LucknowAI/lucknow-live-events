from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from api.core.deps import get_current_admin
from api.core.limiter import limiter
from api.main import app
from api.models.submission import ManualSubmission


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    limiter._storage.reset()
    yield
    limiter._storage.reset()


@pytest.fixture
def as_admin(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_admin, lambda: {"role": "admin"})


async def test_community_submission_is_stored_and_listed_for_admin(client: AsyncClient, as_admin):
    payload = {
        "community_name": "Lucknow Builders",
        "community_url": "https://example.org/lucknow-builders",
    }
    response = await client.post("/api/v1/submissions/communities", json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"

    listed = (await client.get("/api/v1/admin/moderation/communities")).json()
    assert [item["community_name"] for item in listed] == ["Lucknow Builders"]
    assert listed[0]["community_url"] == payload["community_url"]


DIRECTORY = "/api/v1/communities/approved"


async def test_only_approved_communities_are_public(client: AsyncClient, as_admin):
    baseline = (await client.get(DIRECTORY)).json()
    facets = (await client.get("/api/v1/communities")).json()
    payload = {
        "community_name": "Directory Test Group",
        "community_url": "https://example.org/test-118",
        "community_description": "Monthly meetups",
        "submitter_email": "private@example.org",
        "submitter_name": "Private",
        "notes": "Internal note",
    }
    created = await client.post("/api/v1/submissions/communities", json=payload)
    assert created.status_code == 201
    path = f"/api/v1/admin/moderation/communities/{created.json()['id']}"
    assert (await client.get(DIRECTORY)).json() == baseline
    assert (await client.post(f"{path}/approve")).status_code == 200
    assert (await client.get(DIRECTORY)).json() == [
        *baseline,
        {
            "name": "Directory Test Group",
            "url": payload["community_url"],
            "description": "Monthly meetups",
        },
    ]
    assert (await client.get("/api/v1/communities")).json() == facets
    assert (await client.post(f"{path}/reject")).status_code == 200
    assert (await client.get(DIRECTORY)).json() == baseline


async def test_directory_filters_invalid_rows_and_duplicates(client: AsyncClient, db_session):
    baseline = (await client.get(DIRECTORY)).json()
    created = datetime.now(UTC)

    for name, url, kind in [
        ("Developers", "https://example.org/group", "community"),
        (" developers ", "https://example.org/other", "community"),
        ("Test Builders", "http://EXAMPLE.ORG/group/", "community"),
        ("Unsafe", "javascript:alert(1)", "community"),
        ("Private", "https://user:pass@example.org", "community"),
        ("  ", "https://example.org/blank", "community"),
        ("Event", "https://example.org/event", "event"),
    ]:
        db_session.add(
            ManualSubmission(
                created_at=created,
                submission_type=kind,
                community_name=name,
                community_url=url,
                status="approved",
            )
        )
        created += timedelta(seconds=1)
    await db_session.flush()
    rows = (await client.get(DIRECTORY)).json()
    assert rows == [
        *baseline,
        {"name": "Developers", "url": "https://example.org/group", "description": None},
    ]
