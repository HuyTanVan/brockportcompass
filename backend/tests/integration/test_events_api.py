from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
from sqlalchemy.orm import Session

from app.models.location import Location
from app.services.events import service


@pytest.fixture(autouse=True)
def empty_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_cache", None)


def _item(event_id: str, days: float, **changes: object) -> dict:
    start = datetime.now(timezone.utc) + timedelta(days=days)
    return {
        "id": event_id,
        "name": f"Event {event_id} ",
        "organizationName": "Test Club",
        "startsOn": start.isoformat(),
        "endsOn": (start + timedelta(hours=2)).isoformat(),
        "location": "Hartwell Dance Theater",
        "visibility": "Public",
        **changes,
    }


def test_events_are_filtered_sorted_and_matched(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    hall = Location(
        name="Hartwell Hall",
        category="campus_building",
        location=WKTElement("POINT(-77.94 43.21)", srid=4326),
        source_name="synthetic-test-fixture",
    )
    db.add(hall)
    db.flush()
    feed = [
        _item("later", 20, location="Somewhere else"),
        _item("soon", 1),
        _item("ended", -3),
        _item("far", 400),
        _item("private", 2, visibility="Members"),
    ]
    monkeypatch.setattr(service, "fetch_feed", lambda: feed)

    response = client.get("/api/v1/events")

    assert response.status_code == 200
    events = response.json()
    assert [(e["id"], e["location_id"]) for e in events] == [("soon", str(hall.id)), ("later", None)]
    assert events[0]["name"] == "Event soon"
    assert events[0]["url"].endswith("/engage/event/soon")


def test_feed_failure_returns_502(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> list[dict]:
        raise httpx.ConnectError("down")

    monkeypatch.setattr(service, "fetch_feed", fail)
    assert client.get("/api/v1/events").status_code == 502
