import json

import pytest
from pydantic import ValidationError

from app.schemas.route import RouteRequest
from app.services.routing.astar import Node, PedestrianGraph, astar_shortest_path
from app.services.routing.routing_service import (
    EndpointOutsideGraphError,
    GraphDataError,
    GraphUnavailableError,
    calculate_route,
    load_graph,
)


def graph_fixture() -> PedestrianGraph:
    nodes = {
        "start": Node("start", 0.0, 0.0),
        "short": Node("short", 0.0, 0.001),
        "long": Node("long", 0.001, 0.001),
        "goal": Node("goal", 0.0, 0.002),
        "isolated": Node("isolated", 0.0, 0.003),
    }
    return PedestrianGraph(
        nodes=nodes,
        adjacency={
            "start": ("long", "short"),
            "short": ("goal",),
            "long": ("goal",),
            "goal": (),
            "isolated": (),
        },
    )


def test_astar_chooses_shorter_path_and_returns_exploration_count() -> None:
    result = astar_shortest_path(graph_fixture(), "start", "goal")

    assert result is not None
    assert result.node_ids == ("start", "short", "goal")
    assert result.distance_meters == pytest.approx(222.4, abs=1)
    assert result.explored_nodes == 3


def test_astar_returns_no_path_for_disconnected_nodes() -> None:
    assert astar_shortest_path(graph_fixture(), "start", "isolated") is None


def test_route_snaps_endpoints_and_returns_geojson_order() -> None:
    result = calculate_route(
        graph_fixture(),
        origin=(0.0, 0.0),
        destination=(0.0, 0.002),
    )

    assert result is not None
    assert result.geometry_coordinates == ((0.0, 0.0), (0.001, 0.0), (0.002, 0.0))
    assert result.origin_snap_distance_meters == 0
    assert result.destination_snap_distance_meters == 0


def test_route_uses_nearby_reachable_snaps_when_nearest_nodes_are_disconnected() -> None:
    nodes = {
        "origin-island": Node("origin-island", 0.0, 0.0),
        "connected-start": Node("connected-start", 0.0, 0.00005),
        "connected-end": Node("connected-end", 0.0, 0.001),
        "destination-island": Node("destination-island", 0.0, 0.00101),
    }
    graph = PedestrianGraph(
        nodes=nodes,
        adjacency={
            "origin-island": (),
            "connected-start": ("connected-end",),
            "connected-end": ("connected-start",),
            "destination-island": (),
        },
    )

    result = calculate_route(
        graph,
        origin=(0.0, 0.0),
        destination=(0.0, 0.00101),
    )

    assert result is not None
    assert result.geometry_coordinates == ((0.00005, 0.0), (0.001, 0.0))
    assert result.origin_snap_distance_meters == pytest.approx(5.56, abs=0.1)
    assert result.destination_snap_distance_meters == pytest.approx(1.11, abs=0.1)


def test_route_returns_none_when_nearby_nodes_cannot_connect() -> None:
    assert calculate_route(
        graph_fixture(),
        origin=(0.0, 0.0),
        destination=(0.0, 0.003),
    ) is None


def test_route_rejects_endpoints_too_far_from_network() -> None:
    with pytest.raises(EndpointOutsideGraphError, match="Origin"):
        calculate_route(graph_fixture(), origin=(0.0, 0.01), destination=(0.0, 0.002))


def test_route_with_same_snapped_endpoint_has_valid_linestring() -> None:
    result = calculate_route(
        graph_fixture(),
        origin=(0.0, 0.0),
        destination=(0.0, 0.0001),
    )

    assert result is not None
    assert result.path.distance_meters == 0
    assert len(result.geometry_coordinates) == 2
    assert result.geometry_coordinates[0] == result.geometry_coordinates[1]


def test_graph_loader_reports_missing_graph(tmp_path) -> None:
    with pytest.raises(GraphUnavailableError, match="not been installed"):
        load_graph(tmp_path / "missing.json")


def test_route_request_rejects_non_finite_coordinates() -> None:
    with pytest.raises(ValidationError):
        RouteRequest(
            origin={"latitude": float("nan"), "longitude": 0.0},
            destination_id="00000000-0000-0000-0000-000000000000",
        )


def test_graph_loader_rejects_edges_with_unknown_nodes(tmp_path) -> None:
    graph_file = tmp_path / "campus.json"
    graph_file.write_text(
        json.dumps(
            {
                "nodes": [{"id": "a", "latitude": 0, "longitude": 0}],
                "edges": [{"from": "a", "to": "missing"}],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(GraphDataError, match="unknown node"):
        load_graph(graph_file)


def test_graph_loader_honors_one_way_edges(tmp_path) -> None:
    graph_file = tmp_path / "campus.json"
    graph_file.write_text(
        json.dumps(
            {
                "nodes": [
                    {"id": "a", "latitude": 0, "longitude": 0},
                    {"id": "b", "latitude": 0, "longitude": 0.001},
                ],
                "edges": [{"from": "a", "to": "b", "oneway": True}],
            }
        ),
        encoding="utf-8",
    )

    graph = load_graph(graph_file)

    assert astar_shortest_path(graph, "a", "b") is not None
    assert astar_shortest_path(graph, "b", "a") is None
