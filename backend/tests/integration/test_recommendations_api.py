"""Integration tests for POST /recommendations against a real PostGIS test database.

All records are SYNTHETIC test fixtures placed near 0°N 0°E — not real destinations.
"""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.locations.importer import import_records
from app.services.recommendation.service import SERVICE_COVERAGE_WARNING


def synthetic(ref: str, name: str, lng: float, category: str = "food", **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "latitude": 0.0,
        "longitude": lng,
        "attributes": {"synthetic": True, **extra.pop("attributes", {})},
        "source_name": "synthetic-test-fixture",
        "source_ref": f"test:{ref}",
        "provenance": {"note": "synthetic test data"},
        **extra,
    }


FIXTURES = [
    synthetic("burger", "Synthetic Burger", 0.001, attributes={"amenity": "fast_food", "cuisine": ["burger"]}),  # ~111 m
    synthetic("pizza", "Synthetic Pizza", 0.006, attributes={"amenity": "restaurant", "cuisine": ["pizza"]}),  # ~667 m
    synthetic(
        "cafe",
        "Synthetic Cafe",
        0.003,  # ~334 m
        attributes={"amenity": "cafe"},
        opening_hours={"format": "osm", "raw": "Mo-Fr 08:00-17:00"},
    ),
    synthetic("lib", "Synthetic Library", 0.002, category="library"),
    synthetic("far", "Synthetic Far", 0.050),  # ~5.5 km, outside default radius
]

BASE = {"latitude": 0.0, "longitude": 0.0}


def test_distance_baseline(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "method": "distance"}).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Burger", "Synthetic Cafe", "Synthetic Pizza"]
    assert body["category"] == "food"
    assert body["candidates_considered"] == 3  # library filtered by category, far one outside radius
    assert body["effective_weights"] == {"distance": 1.0}


def test_weighted_preference_and_explanations(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "food_preference": ["pizza"]}).json()
    top = body["recommendations"][0]
    assert top["name"] == "Synthetic Pizza"
    assert "preference_match" in top["reasons"] and "unverified_record" in top["reasons"]
    assert set(top["components"]) == {"distance", "budget", "preference", "quality"}
    assert top["components"]["quality"] is None
    assert "Some results have not been verified by a person." in body["warnings"]


def test_food_time_allows_for_round_trip_and_eating(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post(
        "/api/v1/recommendations",
        json={**BASE, "available_time_minutes": 20, "food_preference": ["pizza"]},
    ).json()

    assert "Synthetic Pizza" not in [r["name"] for r in body["recommendations"]]
    assert body["excluded"] == {"beyond_available_time": 1}
    assert any("reserve 10 minutes to eat" in warning for warning in body["warnings"])


def test_open_now_with_fixed_time_and_strict(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    saturday = "2026-11-21T12:00:00"
    body = client.post("/api/v1/recommendations", json={**BASE, "open_now": True, "at_time": saturday}).json()
    assert "Synthetic Cafe" not in [r["name"] for r in body["recommendations"]]
    assert body["excluded"] == {"closed": 1}
    assert any("Opening hours are unknown" in w for w in body["warnings"])

    monday = "2026-11-16T12:00:00"
    body = client.post(
        "/api/v1/recommendations", json={**BASE, "open_now": True, "strict": True, "at_time": monday}
    ).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Cafe"]
    assert body["excluded"] == {"hours_unknown": 2}


def test_study_space_and_service_intents(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "intent": "find_study_space"}).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Library"]

    body = client.post("/api/v1/recommendations", json={**BASE, "intent": "find_service"}).json()
    assert body["recommendations"] == []
    assert SERVICE_COVERAGE_WARNING in body["warnings"]


def test_invalid_requests_rejected(client: TestClient) -> None:
    for payload in (
        {"latitude": 100, "longitude": 0},
        {**BASE, "budget": -5},
        {**BASE, "limit": 0},
        {**BASE, "method": "magic"},
        {**BASE, "weights": {"distance": 0.9, "budget": 0.9, "preference": 0, "quality": 0}},
    ):
        assert client.post("/api/v1/recommendations", json=payload).status_code == 422
