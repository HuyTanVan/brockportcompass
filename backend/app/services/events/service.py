"""Read upcoming public events from Brockport's Engage site and match them to our places.

The feed's coordinates are ignored: some point to other states. The place text is matched
to the locations table instead, and an event with no match has no marker or route.
"""

import logging
import re
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.schemas.event import EventOut

logger = logging.getLogger(__name__)

ENGAGE_URL = "https://brockport.campuslabs.com/engage"
CACHE_SECONDS = 15 * 60
# The feed has events years ahead; show about one semester.
MAX_DAYS_AHEAD = 180

# Words organizers use -> name in the locations table.
PLACE_ALIASES = {
    "tower fine arts": "Tower Fine Arts Center",
    "hartwell": "Hartwell Hall",
    "serc": "Special Events Recreation Center (The SERC)",
    "seymour": "Seymour Union",
}


class EventsUnavailableError(Exception):
    """The Engage feed could not be read and there is no saved copy."""


_lock = threading.Lock()
_cache: tuple[float, list[dict[str, Any]]] | None = None


def fetch_feed() -> list[dict[str, Any]]:
    response = httpx.get(
        f"{ENGAGE_URL}/api/discovery/event/search",
        params={
            "endsAfter": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "orderByField": "endsOn",
            "orderByDirection": "ascending",
            "status": "Approved",
            "take": 100,
        },
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["value"]


def _cached_feed() -> list[dict[str, Any]]:
    global _cache
    with _lock:
        if _cache is not None and time.monotonic() - _cache[0] < CACHE_SECONDS:
            return _cache[1]
        try:
            items = fetch_feed()
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.warning("Engage events feed failed: %s", exc)
            if _cache is None:
                raise EventsUnavailableError from exc
            return _cache[1]  # an old copy is better than none
        _cache = (time.monotonic(), items)
        return items


def match_place(place: str | None, ids_by_name: dict[str, uuid.UUID]) -> uuid.UUID | None:
    def mentions(name: str) -> bool:
        return re.search(rf"\b{re.escape(name)}(?!\w)", place or "", re.IGNORECASE) is not None

    for alias, name in PLACE_ALIASES.items():
        if mentions(alias) and name in ids_by_name:
            return ids_by_name[name]
    found = [name for name in ids_by_name if mentions(name)]
    return ids_by_name[max(found, key=len)] if found else None


def list_upcoming_events(db: Session, now: datetime | None = None) -> list[EventOut]:
    now = now or datetime.now(timezone.utc)
    ids_by_name = {
        name: location_id
        for location_id, name in db.execute(select(Location.id, Location.name).where(Location.is_active.is_(True)))
    }
    events = []
    for item in _cached_feed():
        if item.get("visibility") != "Public":
            continue
        starts_at = datetime.fromisoformat(item["startsOn"])
        ends_at = datetime.fromisoformat(item["endsOn"])
        if ends_at < now or starts_at > now + timedelta(days=MAX_DAYS_AHEAD):
            continue
        place = (item.get("location") or "").strip() or None
        events.append(
            EventOut(
                id=str(item["id"]),
                name=item["name"].strip(),
                organization=item.get("organizationName"),
                starts_at=starts_at,
                ends_at=ends_at,
                place=place,
                location_id=match_place(place, ids_by_name),
                url=f"{ENGAGE_URL}/event/{item['id']}",
            )
        )
    return sorted(events, key=lambda event: event.starts_at)
