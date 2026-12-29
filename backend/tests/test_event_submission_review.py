from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import event, func, select

from api.core.deps import get_current_admin
from api.core.limiter import limiter
from api.main import app
from api.models.event import Event
from api.models.ingest import IngestRun
from api.models.source import Source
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
    response = await client.post(
        "/api/v1/submissions", json={"event_url": "https://example.org/review-me"}
    )
    assert response.status_code == 200
    submission_id = response.json()["id"]

    reviewed = await client.post(f"/api/v1/admin/moderation/submissions/{submission_id}/review")
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "reviewed"
    assert (await client.get("/api/v1/admin/moderation/submissions")).json() == []


async def test_list_links_matching_public_event(client: AsyncClient, db_session, as_admin):
    now = datetime.now(UTC)
    db_session.add(
        Event(
            slug="listed-event",
            title="Listed event",
            canonical_url="https://luma.com/listed///?source=catalogue",
            start_at=now + timedelta(days=1),
            published_at=now,
        )
    )
    await db_session.commit()
    submitted = await client.post(
        "/api/v1/submissions",
        json={"event_url": "http://www.lu.ma/listed/?ref=community#schedule"},
    )
    assert submitted.status_code == 200

    response = await client.get("/api/v1/admin/moderation/submissions")
    assert response.status_code == 200
    assert response.json()[0]["matching_event_slug"] == "listed-event"
    assert (await client.get("/api/v1/events/listed-event")).status_code == 200


@pytest.mark.parametrize(
    ("submitted_url", "expected"),
    [
        ("https://www.Example.org/Path", "match"),
        ("https://example.org/Path///?other=1#part", "match"),
        ("https://example.org/Path#other", "match"),
        ("http://example.org/Path", "match"),
        ("https://example.org/Path", "match"),
        ("HTTPS://Example.org/Path", "match"),
        ("https://lu.ma/Path", "luma-event"),
        ("https://Example.org/path", None),
        ("https://Example.org/Other", None),
        ("https://other.org/Path", None),
        ("https://lu.ma.example.org/Path", None),
        ("https://example.org/registration", None),
        ("https://[not-a-host/Path", None),
        ("/Path", None),
        (None, None),
        ("   ", None),
    ],
)
async def test_canonical_matching_boundaries(client, db_session, as_admin, submitted_url, expected):
    now = datetime.now(UTC)
    db_session.add_all(
        [
            Event(
                slug="match",
                title="Match",
                canonical_url="https://www.Example.org/Path",
                registration_url="https://example.org/registration",
                start_at=now,
                published_at=now,
            ),
            Event(
                slug="luma-event",
                title="Luma event",
                canonical_url="https://luma.com/Path",
                start_at=now,
                published_at=now,
            ),
            ManualSubmission(event_url=submitted_url),
        ]
    )
    await db_session.commit()
    row = (await client.get("/api/v1/admin/moderation/submissions")).json()[0]
    assert row["event_url"] == submitted_url
    assert row["matching_event_slug"] == expected


@pytest.mark.parametrize("hidden", ["draft", "cancelled", "expired", "past"])
async def test_matching_uses_public_detail_visibility(client, db_session, as_admin, hidden):
    now = datetime.now(UTC)
    event_row = Event(
        slug="visibility",
        title="Visibility",
        canonical_url="https://example.org/visibility",
        start_at=now - timedelta(days=5) if hidden == "past" else now + timedelta(days=1),
        published_at=None if hidden == "draft" else now,
        is_cancelled=hidden == "cancelled",
        expires_at=now - timedelta(days=1) if hidden == "expired" else None,
    )
    db_session.add_all([event_row, ManualSubmission(event_url=event_row.canonical_url)])
    await db_session.commit()
    listed = (await client.get("/api/v1/admin/moderation/submissions")).json()
    assert listed[0]["matching_event_slug"] == ("visibility" if hidden == "past" else None)
    assert (await client.get("/api/v1/events/visibility")).status_code == (
        200 if hidden == "past" else 404
    )


async def test_match_tie_and_current_visibility(client, db_session, as_admin):
    now = datetime.now(UTC)
    first = Event(
        slug="a-event",
        title="A",
        canonical_url="https://example.org/tie/",
        start_at=now,
        published_at=None,
    )
    second = Event(
        slug="z-event",
        title="Z",
        canonical_url="https://example.org/tie?source=z",
        start_at=now,
        published_at=now,
    )
    db_session.add_all([first, second, ManualSubmission(event_url="https://example.org/tie")])
    await db_session.commit()

    async def matched():
        return (await client.get("/api/v1/admin/moderation/submissions")).json()[0][
            "matching_event_slug"
        ]

    assert await matched() == "z-event"
    first.published_at = now
    await db_session.commit()
    assert await matched() == "a-event"
    first.is_cancelled = True
    second.is_cancelled = True
    await db_session.commit()
    assert await matched() is None


async def test_queue_order_authorization_and_moderation_do_not_publish(
    client, db_session, as_admin
):
    now = datetime.now(UTC)
    event_row = Event(
        slug="existing",
        title="Existing",
        canonical_url="https://example.org/existing",
        start_at=now,
        published_at=now,
    )
    queued = ManualSubmission(
        event_url=event_row.canonical_url, status="queued", created_at=now - timedelta(hours=2)
    )
    pending = ManualSubmission(
        event_url=None, status="pending", created_at=now - timedelta(hours=1)
    )
    rejected = ManualSubmission(event_url="https://example.org/absent", status="pending")
    db_session.add_all(
        [
            event_row,
            queued,
            pending,
            rejected,
            ManualSubmission(submission_type="community", status="pending"),
            ManualSubmission(event_url="https://example.org/closed", status="reviewed"),
        ]
    )
    await db_session.commit()

    async def counts():
        results = []
        for model in (Event, Source, IngestRun):
            results.append(
                (await db_session.execute(select(func.count()).select_from(model))).scalar_one()
            )
        return results

    before = await counts()
    event_before = (await db_session.execute(select(Event.__table__))).mappings().all()
    listed = (await client.get("/api/v1/admin/moderation/submissions")).json()
    assert [row["id"] for row in listed] == [str(queued.id), str(pending.id), str(rejected.id)]
    assert [row["matching_event_slug"] for row in listed] == ["existing", None, None]
    assert [row["created_at"] for row in listed] == [
        queued.created_at.isoformat().replace("+00:00", "Z"),
        pending.created_at.isoformat().replace("+00:00", "Z"),
        rejected.created_at.isoformat().replace("+00:00", "Z"),
    ]
    for item, action, status in (
        (queued, "review", "reviewed"),
        (pending, "review", "reviewed"),
        (rejected, "reject", "rejected"),
    ):
        response = await client.post(f"/api/v1/admin/moderation/submissions/{item.id}/{action}")
        assert response.json()["status"] == status
    assert (await client.get("/api/v1/admin/moderation/submissions")).json() == []
    assert await counts() == before
    assert (await db_session.execute(select(Event.__table__))).mappings().all() == event_before
    await db_session.refresh(event_row)
    assert event_row.canonical_url == "https://example.org/existing"
    assert event_row.published_at == now
    assert not event_row.is_cancelled
    assert (await client.get("/api/v1/events/existing")).status_code == 200


async def test_queue_requires_admin(client):
    assert (await client.get("/api/v1/admin/moderation/submissions")).status_code in (401, 403)


@pytest.mark.parametrize(
    "urls", [[], [None, "", "   "], ["https://example.org/a", "https://example.org/b"]]
)
async def test_catalogue_lookup_is_bounded(client, db_session, as_admin, urls):
    db_session.add_all([ManualSubmission(event_url=url) for url in urls])
    await db_session.commit()
    statements = []
    connection = db_session.bind.sync_connection

    def collect(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", collect)
    try:
        response = await client.get("/api/v1/admin/moderation/submissions")
    finally:
        event.remove(connection, "before_cursor_execute", collect)
    assert response.status_code == 200
    event_queries = [statement for statement in statements if "FROM events" in statement]
    assert len(event_queries) == (1 if urls and urls[0] else 0)
    if event_queries:
        assert "events.canonical_url, events.slug" in event_queries[0]


async def test_event_submission_can_be_rejected(client: AsyncClient, as_admin):
    response = await client.post(
        "/api/v1/submissions", json={"event_url": "https://example.org/reject-me"}
    )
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


LUMA = {"name": "Luma", "base_url": "https://luma.com/lucknow", "platform": "luma"}
LUCKNOW = {"latitude": 26.85, "longitude": 80.95}


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"categories": [], "allowed_hosts": []},
        {"categories": "Tech"},
        {"categories": None, "allowed_hosts": ["usr-1"]},
        {"categories": [" "]},
        {"categories": ["Tech"], "allowed_hosts": [1]},
        {"categories": ["Tech "]},
        {"categories": ["Tech"], "allowed_hosts": [" usr-1"]},
    ],
    ids=[
        "missing",
        "empty",
        "not-a-list",
        "null",
        "blank-entry",
        "non-text-entry",
        "category-with-space",
        "host-with-space",
    ],
)
async def test_luma_source_that_can_never_add_events_is_rejected(
    client: AsyncClient, as_admin, filters
):
    body = {**LUMA, "config_json": {**LUCKNOW, **filters}}
    response = await client.post("/api/v1/admin/sources", json=body)
    assert response.status_code == 422
    assert "categories" in response.json()["detail"]


@pytest.mark.parametrize("filters", [{"categories": ["Tech"]}, {"allowed_hosts": ["usr-1"]}])
async def test_luma_source_needs_only_one_filter(client: AsyncClient, as_admin, filters):
    body = {**LUMA, "config_json": {**LUCKNOW, **filters}}
    created = await client.post("/api/v1/admin/sources", json=body)
    assert created.status_code == 201

    patched = await client.patch(
        f"/api/v1/admin/sources/{created.json()['id']}", json={"config_json": LUCKNOW}
    )
    assert patched.status_code == 422


BEVY = {"name": "GDG", "base_url": "https://gdg.community.dev/x", "platform": "bevy"}
UNSTOP = {"name": "Unstop", "base_url": "https://unstop.com", "platform": "unstop"}


@pytest.mark.parametrize(
    "chapter_id",
    ["not-a-number", "1227", None, True, False, 0, -5, 12.5],
    ids=["alpha", "numeric-str", "null", "true", "false", "zero", "negative", "float"],
)
async def test_bevy_source_with_invalid_chapter_id_is_rejected(
    client: AsyncClient, as_admin, chapter_id
):
    bad = {"chapter_id": chapter_id}
    created = await client.post("/api/v1/admin/sources", json={**BEVY, "config_json": bad})
    assert created.status_code == 422
    assert isinstance(created.json()["detail"], str)
    assert "chapter_id" in created.json()["detail"]

    valid = await client.post(
        "/api/v1/admin/sources", json={**BEVY, "config_json": {"chapter_id": 1227}}
    )
    assert valid.status_code == 201
    patched = await client.patch(
        f"/api/v1/admin/sources/{valid.json()['id']}", json={"config_json": bad}
    )
    assert patched.status_code == 422
    assert isinstance(patched.json()["detail"], str)


@pytest.mark.parametrize(
    "opportunity_types",
    [[], "hackathons", None, ["invalid"], [123], ["hackathons "]],
    ids=["empty", "not-a-list", "null", "unknown-type", "non-str", "trailing-space"],
)
async def test_unstop_source_with_invalid_opportunity_types_is_rejected(
    client: AsyncClient, as_admin, opportunity_types
):
    bad = {"opportunity_types": opportunity_types}
    created = await client.post("/api/v1/admin/sources", json={**UNSTOP, "config_json": bad})
    assert created.status_code == 422
    assert isinstance(created.json()["detail"], str)
    assert "opportunity_types" in created.json()["detail"]

    valid = await client.post(
        "/api/v1/admin/sources",
        json={**UNSTOP, "config_json": {"opportunity_types": ["hackathons", "workshops"]}},
    )
    assert valid.status_code == 201
    patched = await client.patch(
        f"/api/v1/admin/sources/{valid.json()['id']}", json={"config_json": bad}
    )
    assert patched.status_code == 422
    assert isinstance(patched.json()["detail"], str)


@pytest.mark.parametrize(
    ("latitude", "longitude", "field"),
    [
        ("26.85", 80.95, "latitude"),
        (True, 80.95, "latitude"),
        (None, 80.95, "latitude"),
        (-91, 80.95, "latitude"),
        (91, 80.95, "latitude"),
        (10**400, 80.95, "latitude"),
        (26.85, "80.95", "longitude"),
        (26.85, False, "longitude"),
        (26.85, -181, "longitude"),
        (26.85, 181, "longitude"),
        (26.85, -(10**400), "longitude"),
    ],
    ids=[
        "lat-str",
        "lat-bool",
        "lat-null",
        "lat-too-low",
        "lat-too-high",
        "lat-huge-int",
        "lng-str",
        "lng-bool",
        "lng-too-low",
        "lng-too-high",
        "lng-huge-neg-int",
    ],
)
async def test_luma_source_with_invalid_coordinates_is_rejected(
    client: AsyncClient, as_admin, latitude, longitude, field
):
    bad = {"latitude": latitude, "longitude": longitude, "categories": ["Tech"]}
    created = await client.post("/api/v1/admin/sources", json={**LUMA, "config_json": bad})
    assert created.status_code == 422
    assert isinstance(created.json()["detail"], str)
    assert field in created.json()["detail"]

    valid = await client.post(
        "/api/v1/admin/sources",
        json={**LUMA, "config_json": {**LUCKNOW, "categories": ["Tech"]}},
    )
    assert valid.status_code == 201
    patched = await client.patch(
        f"/api/v1/admin/sources/{valid.json()['id']}", json={"config_json": bad}
    )
    assert patched.status_code == 422
    assert isinstance(patched.json()["detail"], str)


@pytest.mark.parametrize(
    "bad_value", [float("nan"), float("inf"), float("-inf"), 10**400, -(10**400)]
)
def test_luma_non_finite_coordinates_are_rejected(bad_value):
    from api.services import admin_service

    for field in ("latitude", "longitude"):
        config = {**LUCKNOW, "categories": ["Tech"], field: bad_value}
        problem = admin_service.source_config_problem("luma", config)
        assert isinstance(problem, str)
        assert field in problem
