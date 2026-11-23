import json

import pytest

from app.services.routing.astar import astar_shortest_path
from app.services.routing.osm import (
    OVERPASS_QUERY_TEMPLATE,
    PedestrianGraphImportError,
    process_pedestrian_graph,
)
from app.services.routing.routing_service import load_graph


def test_process_overpass_builds_provenanced_pedestrian_graph(tmp_path) -> None:
    export = {
        "osm3s": {"timestamp_osm_base": "2026-11-23T12:00:00Z"},
        "elements": [
            {"type": "node", "id": 1, "lat": 43.0, "lon": -77.0},
            {"type": "node", "id": 2, "lat": 43.0001, "lon": -77.0},
            {"type": "node", "id": 3, "lat": 43.0002, "lon": -77.0},
            {"type": "node", "id": 4, "lat": 43.0003, "lon": -77.0},
            {
                "type": "way",
                "id": 100,
                "nodes": [1, 2, 3],
                "tags": {"highway": "footway"},
            },
            {
                "type": "way",
                "id": 101,
                "nodes": [3, 4],
                "tags": {"highway": "footway", "foot": "no"},
            },
            {
                "type": "way",
                "id": 102,
                "nodes": [3, 4],
                "tags": {"highway": "path", "oneway:foot": "-1"},
            },
        ],
    }

    graph, stats = process_pedestrian_graph(export, collected_at="2026-11-23T12:00:00Z")

    assert stats == {"included_ways": 2, "skipped_ways": 1, "nodes": 4, "edges": 3}
    assert [node["id"] for node in graph["nodes"]] == [
        "osm:node/1",
        "osm:node/2",
        "osm:node/3",
        "osm:node/4",
    ]
    assert graph["edges"] == [
        {
            "from": "osm:node/1",
            "to": "osm:node/2",
            "oneway": False,
            "source_ref": "osm:way/100",
        },
        {
            "from": "osm:node/2",
            "to": "osm:node/3",
            "oneway": False,
            "source_ref": "osm:way/100",
        },
        {
            "from": "osm:node/4",
            "to": "osm:node/3",
            "oneway": True,
            "source_ref": "osm:way/102",
        },
    ]
    assert graph["provenance"]["source_name"] == "OpenStreetMap"
    assert graph["provenance"]["source_data_timestamp"] == "2026-11-23T12:00:00Z"

    graph_file = tmp_path / "campus.json"
    graph_file.write_text(json.dumps(graph), encoding="utf-8")
    loaded_graph = load_graph(graph_file)
    assert astar_shortest_path(loaded_graph, "osm:node/4", "osm:node/3") is not None
    assert astar_shortest_path(loaded_graph, "osm:node/3", "osm:node/4") is None


def test_process_overpass_rejects_missing_way_node_geometry() -> None:
    export = {
        "elements": [
            {"type": "node", "id": 1, "lat": 43.0, "lon": -77.0},
            {
                "type": "way",
                "id": 100,
                "nodes": [1, 2],
                "tags": {"highway": "footway"},
            },
        ]
    }

    with pytest.raises(PedestrianGraphImportError, match="missing nodes"):
        process_pedestrian_graph(export, collected_at="2026-11-23T12:00:00Z")


def test_overpass_query_fetches_way_node_geometry() -> None:
    query = OVERPASS_QUERY_TEMPLATE.format(radius=2_000, lat=43.0, lng=-77.0)

    assert "way(around:2000,43.0,-77.0)" in query
    assert "out body;>;out skel qt;" in query
