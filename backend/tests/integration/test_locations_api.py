"""Integration tests for /locations against a real PostGIS test database.

All records below are SYNTHETIC test fixtures placed near 0°N 0°E — not real destinations.
"""

import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.locations.importer import import_records

# One degree of longitude at the equator ≈ 111,195 m, so 0.001° ≈ 111 m.
METERS_PER_MILLIDEGREE = 111.195


def synthetic(ref: str, name: str, lng: float, category: str = "food") -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "latitude": 0.0,
        "longitude": lng,
        "attributes": {"synthetic": True},
        "source_name": "synthetic-test-fixture",
        "source_ref": f"test:{ref}",
        "provenance": {"note": "synthetic test data"},
    }


FIXTURES = [
    synthetic("far", "Synthetic Far Cafe", 0.010),  # ~1112 m
    synthetic("near", "Synthetic Near Diner", 0.001),  # ~111 m
    synthetic("mid", "Synthetic Mid Grill", 0.005),  # ~556 m
    synthetic("lib", "Synthetic Library", 0.002, category="library"),  # ~222 m
]


def test_nearby_returns_destinations_in_distance_order(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)

    response = client.get("/api/v1/locations/nearby", params={"latitude": 0, "longitude": 0, "radius_meters": 2000})

    assert response.status_code == 200
    items = response.json()["items"]
    assert [i["name"] for i in items] == [
        "Synthetic Near Diner",
        "Synthetic Library",
        "Synthetic Mid Grill",
        "Synthetic Far Cafe",
    ]
    assert abs(items[0]["distance_meters"] - METERS_PER_MILLIDEGREE) < 1
    assert items[0]["latitude"] == 0.0 and items[0]["longitude"] == 0.001
    assert items[0]["verified"] is False


def test_nearby_respects_radius_category_and_limit(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)

    within_600 = client.get(
        "/api/v1/locations/nearby", params={"latitude": 0, "longitude": 0, "radius_meters": 600}
    ).json()["items"]
    assert {i["name"] for i in within_600} == {"Synthetic Near Diner", "Synthetic Library", "Synthetic Mid Grill"}

    food = client.get(
        "/api/v1/locations/nearby",
        params={"latitude": 0, "longitude": 0, "radius_meters": 2000, "category": "food", "limit": 2},
    ).json()["items"]
    assert [i["name"] for i in food] == ["Synthetic Near Diner", "Synthetic Mid Grill"]


def test_nearby_empty_result(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    response = client.get("/api/v1/locations/nearby", params={"latitude": 45, "longitude": 45})
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_list_and_get(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)

    body = client.get("/api/v1/locations", params={"category": "food"}).json()
    assert body["total"] == 3
    assert [i["name"] for i in body["items"]] == sorted(i["name"] for i in body["items"])

    location_id = body["items"][0]["id"]
    detail = client.get(f"/api/v1/locations/{location_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == location_id

    assert client.get(f"/api/v1/locations/{uuid.uuid4()}").status_code == 404


def test_import_is_idempotent_and_updates(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    renamed = [{**FIXTURES[1], "name": "Synthetic Near Diner (renamed)"}]
    import_records(db, renamed)

    body = client.get("/api/v1/locations").json()
    assert body["total"] == len(FIXTURES)
    assert "Synthetic Near Diner (renamed)" in {i["name"] for i in body["items"]}


def test_invalid_parameters_are_rejected(client: TestClient) -> None:
    nearby = "/api/v1/locations/nearby"
    assert client.get(nearby, params={"latitude": 91, "longitude": 0}).status_code == 422
    assert client.get(nearby, params={"latitude": 0, "longitude": -181}).status_code == 422
    assert client.get(nearby, params={"latitude": 0}).status_code == 422
    assert client.get(nearby, params={"latitude": 0, "longitude": 0, "radius_meters": 0}).status_code == 422
    assert client.get(nearby, params={"latitude": 0, "longitude": 0, "radius_meters": 50_000}).status_code == 422
    assert client.get(nearby, params={"latitude": 0, "longitude": 0, "category": "bogus"}).status_code == 422
    assert client.get("/api/v1/locations/not-a-uuid").status_code == 422
