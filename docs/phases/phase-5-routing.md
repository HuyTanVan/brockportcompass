# Phase 5 — A* routing

## Implemented

- `services/routing/astar.py` runs A* over pedestrian nodes. Edge weights and
  the admissible heuristic are great-circle distances in meters.
- `services/routing/routing_service.py` validates and loads the campus graph,
  snaps route endpoints to nodes within 100 meters, and, when the nearest
  nodes are disconnected, chooses nearby nodes only if a directed walking path
  exists between them. It formats the path as GeoJSON coordinates.
- `scripts.fetch_pedestrian_graph` mirrors the destination-data workflow:
  download an Overpass snapshot with metadata, then process it into
  `data/graph/campus_pedestrian.json`. It can reprocess snapshots with
  `--from-raw`; shared retry logic is in `scripts/overpass.py`.
- `POST /api/v1/routes` accepts:

  ```json
  {
    "origin": {"latitude": 43.2097, "longitude": -77.9519},
    "destination_id": "00000000-0000-0000-0000-000000000000"
  }
  ```

- A successful response contains the GeoJSON `LineString`, distance,
  explored-node count, and origin/destination snap distances. Errors distinguish
  missing/invalid graph data (503), endpoints outside graph coverage (422),
  and missing destination or disconnected route (404).
- `data/graph/campus_pedestrian.json` is the required input file. Its format
  and edge direction rules are documented in [data/README.md](../../data/README.md#pedestrian-graph).

## Remaining limitations

The map UI requests and draws routes, and recalculates an active route when
live location moves at least 75 meters. A* optimizes distance only;
accessibility and travel-time weighting are not modeled. Review OSM access
tags and visually validate the fetched campus graph before relying on routes.

## Verification

Run the graph-conversion, routing, and API tests from `backend/`:

```powershell
python -m pytest tests/unit/test_pedestrian_osm.py tests/unit/test_routing.py tests/integration/test_routes_api.py
```
