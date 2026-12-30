from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from api.core.deps import get_current_admin
from api.core.limiter import limiter
from api.main import app
from api.models.submission import ManualSubmission
from api.services import discovery_service


@pytest.fixture(autouse=True)
def clear_directory_cache():
    discovery_service.invalidate_approved_communities_cache()
    yield
    discovery_service.invalidate_approved_communities_cache()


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


async def test_approved_list_requires_admin_and_excludes_pending(client: AsyncClient, as_admin):
    approved = await client.post(
        "/api/v1/submissions/communities",
        json={"community_name": "Approved Group", "community_url": "https://example.org/approved"},
    )
    pending = await client.post(
        "/api/v1/submissions/communities",
        json={"community_name": "Pending Group", "community_url": "https://example.org/pending"},
    )
    assert approved.status_code == pending.status_code == 201
    assert (
        await client.post(f"/api/v1/admin/moderation/communities/{approved.json()['id']}/approve")
    ).status_code == 200

    path = "/api/v1/admin/moderation/communities?status=approved"
    response = await client.get(path)
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [approved.json()["id"]]

    app.dependency_overrides.pop(get_current_admin)
    assert (await client.get(path)).status_code in (401, 403)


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


async def test_directory_filters_invalid_rows_and_duplicates(
    client: AsyncClient, db_session, caplog
):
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
    discovery_service.invalidate_approved_communities_cache()
    rows = (await client.get(DIRECTORY)).json()
    assert rows == [
        *baseline,
        {"name": "Developers", "url": "https://example.org/group", "description": None},
    ]
    assert "Unsafe" in caplog.text
    assert "Private" in caplog.text
    assert "javascript:alert(1)" not in caplog.text
    assert "user:pass" not in caplog.text


async def test_directory_cache_expires_and_moderation_invalidates_it(
    client: AsyncClient, as_admin, db_session, monkeypatch
):
    now = 100.0
    monkeypatch.setattr(discovery_service, "monotonic", lambda: now)
    created = await client.post(
        "/api/v1/submissions/communities",
        json={"community_name": "Cache Group", "community_url": "https://example.org/cache"},
    )
    assert created.status_code == 201
    path = f"/api/v1/admin/moderation/communities/{created.json()['id']}"
    execute = AsyncMock(wraps=db_session.execute)
    monkeypatch.setattr(db_session, "execute", execute)
    baseline = (await client.get(DIRECTORY)).json()
    now += 59
    assert (await client.get(DIRECTORY)).json() == baseline
    assert execute.await_count == 1
    now += 1
    assert (await client.get(DIRECTORY)).json() == baseline
    assert execute.await_count == 2

    assert (await client.post(f"{path}/approve")).status_code == 200
    execute.reset_mock()
    approved = (await client.get(DIRECTORY)).json()
    assert approved[-1]["name"] == "Cache Group"
    assert (await client.get(DIRECTORY)).json() == approved
    assert execute.await_count == 1

    assert (await client.post(f"{path}/reject")).status_code == 200
    execute.reset_mock()
    assert (await client.get(DIRECTORY)).json() == baseline
    assert execute.await_count == 1


async def test_inflight_read_cannot_restore_invalidated_directory(monkeypatch):
    async def load(db):
        discovery_service.invalidate_approved_communities_cache()
        return []

    loader = AsyncMock(side_effect=load)
    monkeypatch.setattr(discovery_service, "_load_approved_communities", loader)
    db = AsyncMock()
    await discovery_service.list_approved_communities(db)
    await discovery_service.list_approved_communities(db)
    assert loader.await_count == 2


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_malformed_community_id_is_rejected(client: AsyncClient, as_admin, decision):
    response = await client.post(f"/api/v1/admin/moderation/communities/not-a-uuid/{decision}")
    assert response.status_code == 422


@pytest.mark.parametrize("bad_status", ["invalid", "queued", ""])
async def test_invalid_community_status_filter_is_rejected(
    client: AsyncClient, as_admin, bad_status
):
    response = await client.get(
        "/api/v1/admin/moderation/communities", params={"status": bad_status}
    )
    assert response.status_code == 422
