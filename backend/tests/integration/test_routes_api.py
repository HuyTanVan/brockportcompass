from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.routes.routes import get_graph
from app.main import app
from app.services.locations.importer import import_records
from app.services.routing.astar import Node, PedestrianGraph


def test_post_routes_returns_walking_geometry(client: TestClient, db: Session) -> None:
    import_records(
        db,
        [
            {
                "name": "Synthetic Route Destination",
                "category": "food",
                "latitude": 0.0,
                "longitude": 0.001,
                "attributes": {"synthetic": True},
                "source_name": "synthetic-test-fixture",
                "source_ref": "test:route-destination",
                "provenance": {"note": "synthetic test data"},
            }
        ],
    )
    destination_id = client.get("/api/v1/locations").json()["items"][0]["id"]
    graph = PedestrianGraph(
        nodes={
            "start": Node("start", 0.0, 0.0),
            "end": Node("end", 0.0, 0.001),
        },
        adjacency={"start": ("end",), "end": ("start",)},
    )
    app.dependency_overrides[get_graph] = lambda: graph
    try:
        response = client.post(
            "/api/v1/routes",
            json={
                "origin": {"latitude": 0.0, "longitude": 0.0},
                "destination_id": destination_id,
            },
        )
    finally:
        app.dependency_overrides.pop(get_graph, None)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["destination_id"] == destination_id
    assert body["geometry"] == {
        "type": "LineString",
        "coordinates": [[0.0, 0.0], [0.001, 0.0]],
    }
    assert 110 < body["distance_meters"] < 112
