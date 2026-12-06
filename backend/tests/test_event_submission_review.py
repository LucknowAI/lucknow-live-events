import pytest
from httpx import AsyncClient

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
