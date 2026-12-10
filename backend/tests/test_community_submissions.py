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
