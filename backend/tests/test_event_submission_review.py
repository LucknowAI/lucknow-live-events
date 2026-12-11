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


async def test_queued_submission_from_old_pipeline_is_listed(
    client: AsyncClient, db_session, as_admin
):
    db_session.add(ManualSubmission(event_url="https://example.org/old-queue", status="queued"))
    await db_session.commit()

    listed = (await client.get("/api/v1/admin/moderation/submissions")).json()
    assert [item["event_url"] for item in listed] == ["https://example.org/old-queue"]


@pytest.mark.parametrize(
    "body",
    [
        {"name": "GDG", "base_url": "https://gdg.community.dev/x", "platform": "bevy"},
        {"name": "C", "base_url": "https://commudle.com/x", "platform": "commudle"},
    ],
    ids=["bevy-without-chapter-id", "unknown-platform"],
)
async def test_source_the_engine_cannot_run_is_rejected(client: AsyncClient, as_admin, body):
    response = await client.post("/api/v1/admin/sources", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)  # Mission Control renders detail as text


async def test_patch_cannot_drop_required_source_config(client: AsyncClient, as_admin):
    body = {
        "name": "GDG",
        "base_url": "https://gdg.community.dev/x",
        "platform": "bevy",
        "config_json": {"chapter_id": 1},
    }
    created = await client.post("/api/v1/admin/sources", json=body)
    assert created.status_code == 201

    patched = await client.patch(
        f"/api/v1/admin/sources/{created.json()['id']}", json={"config_json": {}}
    )
    assert patched.status_code == 422
