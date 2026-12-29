"""Unstop's public opportunity API; config lists opportunity_types to search.

Live listings omit start_date, so fetch_detail fills it from the public detail
endpoint. That start_date is when registration opens, so rounds held after
registration closes give the event dates when Unstop lists them. The search also
returns ended opportunities back to 2022; the listing's end_date drops them
before any detail request.
"""

from datetime import UTC, datetime, timedelta

from engine import http
from engine.models import NormalizedEvent
from engine.sources.base import Rejection
from engine.text import html_to_text

API = "https://unstop.com/api/public"
_TYPES = {"hackathons", "competitions", "workshops"}
_MAX_PAGES = 100


class Unstop:
    async def list_events(self, config: dict) -> list[dict]:
        kinds = config["opportunity_types"]
        if (
            not isinstance(kinds, list)
            or not kinds
            or any(not isinstance(k, str) or k not in _TYPES for k in kinds)
        ):
            raise ValueError(
                "Unstop opportunity_types must list hackathons, competitions or workshops"
            )
        items: dict[str, dict] = {}
        # Same cut-off as rules.valid_dates, which would reject them after the fetch.
        cutoff = datetime.now(UTC) - timedelta(days=1)
        for kind in dict.fromkeys(kinds):
            for number in range(1, _MAX_PAGES + 1):
                params = {
                    "opportunity": kind,
                    "searchTerm": "lucknow",
                    "per_page": 50,
                    "page": number,
                }
                response = await http.get(f"{API}/opportunity/search-result", params=params)
                page = response.json()["data"]
                if page["current_page"] != number:
                    raise RuntimeError("Unstop pagination did not advance")
                for item in page["data"]:
                    if not _ended_before(item, cutoff):
                        items.setdefault(self.external_id(item), item)
                if page["next_page_url"] is None:
                    break
            else:
                raise RuntimeError(f"Unstop {kind}: more than {_MAX_PAGES} pages")
        return list(items.values())

    def external_id(self, item: dict) -> str:
        return str(item["id"])

    async def fetch_detail(self, item: dict) -> dict:
        if item.get("start_date"):
            return item
        response = await http.get(f"{API}/competition/{int(item['id'])}")
        detail = response.json()["data"]["competition"]
        if self.external_id(detail) != self.external_id(item):
            raise ValueError("Unstop detail ID differs from listing ID")
        return {**item, **detail}

    def to_event(self, raw: dict, config: dict) -> NormalizedEvent | Rejection:
        if raw.get("region") not in ("online", "offline", "hybrid"):
            return Rejection("unsupported_region")
        if not raw.get("start_date"):
            return Rejection("missing_event_start")
        place = raw.get("address_with_country_logo") or {}
        if not any(
            place.get(k) not in (None, "")
            for k in ("address", "city", "name", "state", "lat", "lng")
        ):
            place = (raw.get("locations") or [place])[0]
        if isinstance(place, str):
            place = {"address": place}
        # Unstop gives no coordinates, so rules.in_lucknow falls back to "lucknow"
        # in the address, which "IIM Lucknow Noida Campus, Noida" passes. A set
        # city is the better signal.
        city = place.get("city")
        if (
            raw["region"] != "online"
            and isinstance(city, str)
            and city.strip()
            and "lucknow" not in city.casefold()
        ):
            return Rejection("outside_lucknow")
        parts = [place.get("address"), place.get("city") or place.get("name"), place.get("state")]
        address = ", ".join(dict.fromkeys(part for part in parts if part)) or None
        url = "https://unstop.com/" + raw["public_url"].lstrip("/")
        paid = raw.get("paid", raw.get("isPaid"))
        organisation = (raw.get("organisation") or {}).get("name")
        start_at, end_at = _event_window(raw)
        return NormalizedEvent(
            external_id=self.external_id(raw),
            title=raw["title"],
            description=html_to_text(raw.get("details")),
            start_at=start_at,
            end_at=end_at,
            mode="online" if raw["region"] == "online" else "offline",
            venue_name=place.get("address"),
            address=address,
            lat=place.get("lat"),
            lng=place.get("lng"),
            organizer_name=organisation,
            community_name=organisation,
            canonical_url=url,
            registration_url=raw.get("regn_url") or url,
            poster_url=raw.get("logoUrl2") or None,
            is_free=not paid if isinstance(paid, (bool, int)) and paid in (0, 1) else None,
            source_platform="unstop",
        )


def _event_window(raw: dict) -> tuple:
    # start_date/end_date open at registration. Rounds that start once
    # registration has closed (the hackathon, the demo day) are the event.
    # Without such a round nothing better is published, so keep the window.
    closes = _instant((raw.get("regnRequirements") or {}).get("end_regn_dt"))
    stages = [
        (start, _instant(detail.get("end_date")))
        for round_ in raw.get("rounds") or []
        for detail in round_.get("details") or []
        if closes and (start := _instant(detail.get("start_date"))) and start >= closes
    ]
    if not stages:
        return raw["start_date"], raw.get("end_date")
    start = min(begin for begin, _ in stages)
    end = max((finish for _, finish in stages if finish), default=None)
    if end is None or end < start:
        # Rounds without a usable end: the listing's end still bounds the event.
        listed = _instant(raw.get("end_date"))
        end = listed if listed and listed >= start else None
    return start, end


def _instant(value) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else None


def _ended_before(item: dict, cutoff: datetime) -> bool:
    # A missing or unreadable end_date keeps the item; the rules decide later.
    try:
        return datetime.fromisoformat(item["end_date"]) < cutoff
    except (KeyError, TypeError, ValueError):
        return False
