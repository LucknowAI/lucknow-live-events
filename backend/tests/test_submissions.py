import sys

import pytest
from httpx import AsyncClient

from api.core.config import settings
from api.core.deps import get_current_admin
from api.core.limiter import limiter
from api.main import app


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    limiter._storage.reset()
    yield
    limiter._storage.reset()


@pytest.fixture
def as_admin(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_admin, lambda: {"role": "admin"})


async def test_submission_is_stored_pending_and_listed_for_admin(client: AsyncClient, as_admin):
    url = "https://example.org/some-meetup"
    response = await client.post("/api/v1/submissions", json={"event_url": url})
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    # The old worker package is gone; submitting must not import one.
    assert not any(name == "workers" or name.startswith("workers.") for name in sys.modules)

    listed = (await client.get("/api/v1/admin/moderation/submissions")).json()
    assert [item["event_url"] for item in listed] == [url]


async def test_public_topics_still_served(client: AsyncClient):
    assert (await client.get("/api/v1/topics")).status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/admin/discovery/run",
        "/api/v1/admin/sources/crawl/run-all",
        "/api/v1/admin/events/expire-now",
        "/api/v1/admin/events/fix-bad-dates",
    ],
)
async def test_ai_and_crawl_triggers_are_gone(client: AsyncClient, as_admin, path):
    assert (await client.post(path)).status_code in (404, 405)


async def _submit(client: AsyncClient, forwarded_for: str | None = None) -> int:
    headers = {"X-Forwarded-For": forwarded_for} if forwarded_for else {}
    res = await client.post(
        "/api/v1/submissions", json={"event_url": "https://example.org/meetup"}, headers=headers
    )
    return res.status_code


async def test_submission_rate_limit_separates_forwarded_ips_from_trusted_proxy(
    client: AsyncClient, monkeypatch
):
    monkeypatch.setattr(settings, "FORWARDED_ALLOW_IPS", "127.0.0.1")
    assert [await _submit(client, "203.0.113.1") for _ in range(5)] == [200] * 5
    assert await _submit(client, "203.0.113.1") == 429
    assert await _submit(client, "203.0.113.2") == 200


async def test_submission_rate_limit_ignores_forged_headers(client: AsyncClient, monkeypatch):
    # Untrusted peer (127.0.0.1 not in 10.0.0.0/8): forged header is ignored.
    monkeypatch.setattr(settings, "FORWARDED_ALLOW_IPS", "10.0.0.0/8")
    assert [await _submit(client, f"198.51.100.{i}") for i in range(5)] == [200] * 5
    assert await _submit(client, "198.51.100.99") == 429

    # Trusted proxy with forged left hop: keys on the right-hand real IP.
    limiter._storage.reset()
    monkeypatch.setattr(settings, "FORWARDED_ALLOW_IPS", "127.0.0.1")
    assert [await _submit(client, f"1.1.1.{i}, 203.0.113.9") for i in range(5)] == [200] * 5
    assert await _submit(client, "1.1.1.99, 203.0.113.9") == 429


async def test_event_submission_can_be_marked_reviewed(client: AsyncClient, as_admin):
    response = await client.post("/api/v1/submissions", json={"event_url": "https://example.org/review-me"})
    assert response.status_code == 200
    submission_id = response.json()["id"]

    reviewed = await client.post(f"/api/v1/admin/moderation/submissions/{submission_id}/review")
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "reviewed"
    assert (await client.get("/api/v1/admin/moderation/submissions")).json() == []


async def test_event_submission_can_be_rejected(client: AsyncClient, as_admin):
    response = await client.post("/api/v1/submissions", json={"event_url": "https://example.org/reject-me"})
    assert response.status_code == 200
    submission_id = response.json()["id"]

    rejected = await client.post(f"/api/v1/admin/moderation/submissions/{submission_id}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert (await client.get("/api/v1/admin/moderation/submissions")).json() == []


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
