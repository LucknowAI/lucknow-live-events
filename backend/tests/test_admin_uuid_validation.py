import pytest
from httpx import AsyncClient

from api.core.deps import get_current_admin
from api.main import app


@pytest.fixture
def as_admin(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_current_admin, lambda: {"role": "admin"})


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/api/v1/admin/moderation/submissions/not-a-uuid/review", None),
        ("POST", "/api/v1/admin/moderation/submissions/not-a-uuid/reject", None),
        ("PUT", "/api/v1/admin/events/not-a-uuid", {"title": "Updated"}),
        ("PATCH", "/api/v1/admin/events/not-a-uuid/feature", None),
        ("PATCH", "/api/v1/admin/events/not-a-uuid/cancel", None),
        ("DELETE", "/api/v1/admin/events/not-a-uuid", None),
        ("PATCH", "/api/v1/admin/sources/not-a-uuid", {"enabled": False}),
        ("POST", "/api/v1/admin/sources/not-a-uuid/status", {"status": "active"}),
        ("DELETE", "/api/v1/admin/sources/not-a-uuid", None),
    ],
    ids=[
        "review-submission",
        "reject-submission",
        "update-event",
        "feature-event",
        "cancel-event",
        "delete-event",
        "patch-source",
        "set-source-status",
        "delete-source",
    ],
)
async def test_malformed_admin_ids_return_422(
    client: AsyncClient, as_admin, method: str, path: str, payload: dict | None
):
    response = await client.request(method, path, json=payload)
    assert response.status_code == 422
