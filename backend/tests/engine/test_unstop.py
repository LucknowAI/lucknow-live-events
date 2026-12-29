import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from api.models.source import Source
from engine.models import NormalizedEvent
from engine.sources import REGISTRY, unstop
from engine.sources.base import Rejection

FIXTURES = Path(__file__).parents[1] / "fixtures" / "unstop"
TYPES = ["hackathons", "competitions", "workshops"]


def fixture(mode):
    return json.loads((FIXTURES / f"{mode}.json").read_text())


def response(data):
    return httpx.Response(200, json={"data": data}, request=httpx.Request("GET", unstop.API))


@pytest.mark.parametrize(
    "mode,start",
    [
        ("offline", datetime(2026, 3, 6, 6, 30, tzinfo=UTC)),
        ("online", datetime(2025, 9, 25, 9, 45, 38, tzinfo=UTC)),
    ],
)
async def test_fixture_to_event_uses_event_dates(monkeypatch, mode, start):
    raw = fixture(mode)
    raw["regnRequirements"] = {"start_regn_dt": "2000-01-01T00:00:00+05:30"}
    if mode == "offline":  # the captured event is in Unnao
        raw["address_with_country_logo"]["city"] = "Lucknow"
    listing = {k: v for k, v in raw.items() if k != "start_date"}

    async def get(url):
        assert url == f"{unstop.API}/competition/{raw['id']}"
        return response({"competition": raw})

    monkeypatch.setattr(unstop.http, "get", get)
    adapter = REGISTRY["unstop"]
    event = adapter.to_event(await adapter.fetch_detail(listing), {})
    assert isinstance(event, NormalizedEvent)
    assert adapter.external_id(listing) == event.external_id == str(raw["id"])
    assert event.mode == mode and event.start_at == start
    assert event.end_at == datetime.fromisoformat(raw["end_date"]).astimezone(UTC)
    assert event.canonical_url == "https://unstop.com/" + raw["public_url"]
    assert event.registration_url == event.canonical_url
    assert event.organizer_name == event.community_name == raw["organisation"]["name"]
    assert event.is_free is True and event.source_platform == "unstop"
    assert "<" not in event.description and "&amp;" not in event.description
    assert event.address == (
        "Chandigarh University Uttar Pradesh, Lucknow, Uttar Pradesh" if mode == "offline" else None
    )


def test_rounds_after_registration_closes_give_the_event_dates():
    # Shape and dates of competition 1817798: start_date/end_date span
    # registration; the hackathon and demo day are rounds 4 and 5.
    raw = fixture("online")
    raw.update(
        start_date="2026-11-18T00:00:00+05:30",
        end_date="2026-12-09T19:00:00+05:30",
        regnRequirements={"end_regn_dt": "2026-11-27T23:59:44+05:30"},
        rounds=[
            {"details": [{"start_date": start, "end_date": end}]}
            for start, end in [
                ("2026-11-18T00:00:00+05:30", "2026-11-27T23:59:00+05:30"),
                ("2026-11-27T00:00:00+05:30", "2026-12-01T23:59:00+05:30"),
                ("2026-12-08T09:30:00+05:30", "2026-12-09T11:00:00+05:30"),
                ("2026-12-09T16:00:00+05:30", "2026-12-09T19:00:00+05:30"),
            ]
        ],
    )
    event = REGISTRY["unstop"].to_event(raw, {})
    assert event.start_at == datetime(2026, 12, 8, 4, 0, tzinfo=UTC)
    assert event.end_at == datetime(2026, 12, 9, 13, 30, tzinfo=UTC)


def test_rounds_without_end_dates_keep_the_listed_end():
    raw = fixture("online")
    raw.update(
        start_date="2026-11-18T00:00:00+05:30",
        end_date="2026-12-09T19:00:00+05:30",
        regnRequirements={"end_regn_dt": "2026-11-27T23:59:44+05:30"},
        rounds=[{"details": [{"start_date": "2026-12-08T09:30:00+05:30", "end_date": None}]}],
    )
    event = REGISTRY["unstop"].to_event(raw, {})
    assert event.start_at == datetime(2026, 12, 8, 4, 0, tzinfo=UTC)
    assert event.end_at == datetime(2026, 12, 9, 13, 30, tzinfo=UTC)


async def test_pagination_all_types_and_duplicate_ids(monkeypatch):
    # The captured events have ended; drop end_date so the listing keeps them.
    records, calls = [{**fixture(m), "end_date": None} for m in ("offline", "online")], []

    async def get(url, *, params):
        assert url == f"{unstop.API}/opportunity/search-result"
        calls.append(params)
        number = params["page"]
        return response(
            {
                "current_page": number,
                "data": [records[number - 1]],
                "next_page_url": "page=2" if number == 1 else None,
            }
        )

    monkeypatch.setattr(unstop.http, "get", get)
    items = await REGISTRY["unstop"].list_events({"opportunity_types": TYPES})
    assert [item["id"] for item in items] == [row["id"] for row in records]
    assert calls == [
        {"opportunity": kind, "searchTerm": "lucknow", "per_page": 50, "page": n}
        for kind in TYPES
        for n in [1, 2]
    ]
    # Complete listings need no extra network request.
    assert await REGISTRY["unstop"].fetch_detail(records[0]) is records[0]


async def test_ended_listing_items_are_dropped_before_any_detail_call(monkeypatch):
    now = datetime.now(UTC)
    rows = [
        {"id": 1, "end_date": (now - timedelta(days=3)).isoformat()},  # ended
        {"id": 2, "end_date": (now - timedelta(hours=2)).isoformat()},  # within a day
        {"id": 3, "end_date": (now + timedelta(days=5)).isoformat()},
        {"id": 4},  # no end_date: kept for the rules to judge
    ]

    async def get(url, *, params):
        return response({"current_page": 1, "data": rows, "next_page_url": None})

    monkeypatch.setattr(unstop.http, "get", get)
    items = await REGISTRY["unstop"].list_events({"opportunity_types": ["hackathons"]})
    assert [item["id"] for item in items] == [2, 3, 4]


@pytest.mark.parametrize("page,reason", [(2, "did not advance"), (1, "more than")])
async def test_pagination_is_bounded(monkeypatch, page, reason):
    async def get(url, *, params):
        return response({"current_page": page, "data": [], "next_page_url": "page=2"})

    monkeypatch.setattr(unstop.http, "get", get)
    monkeypatch.setattr(unstop, "_MAX_PAGES", 1)
    with pytest.raises(RuntimeError, match=reason):
        await REGISTRY["unstop"].list_events({"opportunity_types": ["hackathons"]})


@pytest.mark.parametrize("kinds", [[], "hackathons", ["jobs"], [{}]])
async def test_invalid_types_make_no_request(monkeypatch, kinds):
    async def get(*args, **kwargs):
        pytest.fail("Invalid config must fail before a request")

    monkeypatch.setattr(unstop.http, "get", get)
    with pytest.raises(ValueError):
        await REGISTRY["unstop"].list_events({"opportunity_types": kinds})


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"region": "global"}, "unsupported_region"),
        ({"start_date": None}, "missing_event_start"),
    ],
)
def test_missing_or_ambiguous_data_is_rejected(change, reason):
    assert REGISTRY["unstop"].to_event({**fixture("online"), **change}, {}) == Rejection(reason)


@pytest.mark.parametrize("city,kept", [("Noida", False), ("Unnao", False), ("Lucknow", True)])
def test_offline_city_outside_lucknow_is_rejected(city, kept):
    raw = fixture("offline")
    raw["address_with_country_logo"] = {"address": "IIM Lucknow Noida Campus", "city": city}
    event = REGISTRY["unstop"].to_event(raw, {})
    assert isinstance(event, NormalizedEvent) if kept else event == Rejection("outside_lucknow")


@pytest.mark.parametrize("primary", [None, {"address": "", "city": "", "lat": None}])
def test_location_fallback_and_unknown_fee(primary):
    raw = fixture("offline")
    raw.update(address_with_country_logo=primary, locations=[{"name": "Lucknow"}], paid=None)
    event = REGISTRY["unstop"].to_event(raw, {})
    assert event.address == "Lucknow" and event.is_free is None
    raw["address_with_country_logo"] = {"lat": 0, "lng": 0}
    event = REGISTRY["unstop"].to_event(raw, {})
    assert event.lat == event.lng == 0 and event.address is None


async def test_wrong_detail_id_is_rejected(monkeypatch):
    async def get(url):
        return response({"competition": fixture("online")})

    monkeypatch.setattr(unstop.http, "get", get)
    with pytest.raises(ValueError, match="ID differs"):
        await REGISTRY["unstop"].fetch_detail({"id": fixture("offline")["id"]})


@pytest.mark.parametrize(
    "old_config", [None, {"max_items": 7}, {"opportunity_types": ["workshops"]}]
)
async def test_seed_is_idempotent_and_preserves_custom_settings(
    db_session, monkeypatch, old_config
):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3]))
    from scripts import seed_sources

    spec = next(row for row in seed_sources.INITIAL_SOURCES if row["platform"] == "unstop")
    if old_config is not None:
        db_session.add(
            Source(
                name=spec["name"],
                platform="unstop",
                base_url=spec["base_url"],
                enabled=False,
                status="blacklisted",
                config_json=old_config,
            )
        )
        await db_session.commit()

    @asynccontextmanager
    async def session():
        yield db_session

    monkeypatch.setattr(seed_sources, "SessionLocal", session)
    monkeypatch.setattr(seed_sources, "INITIAL_SOURCES", [spec])
    await seed_sources.seed()
    await seed_sources.seed()
    rows = (await db_session.scalars(select(Source))).all()
    assert len(rows) == 1
    expected = dict(spec["config_json"] if old_config is None else old_config)
    expected.setdefault("opportunity_types", spec["config_json"]["opportunity_types"])
    assert rows[0].config_json == expected
    assert rows[0].enabled is (old_config is None)
    assert rows[0].status == ("active" if old_config is None else "blacklisted")
