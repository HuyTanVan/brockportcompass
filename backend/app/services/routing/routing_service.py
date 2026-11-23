"""Load campus graph data and plan walking routes over it."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.routing.astar import (
    Node,
    PathResult,
    PedestrianGraph,
    astar_shortest_path,
    distance_meters,
)

MAX_SNAP_DISTANCE_METERS = 100.0


class GraphUnavailableError(RuntimeError):
    """Raised when the configured campus graph file does not exist."""


class GraphDataError(RuntimeError):
    """Raised when the configured campus graph is invalid."""


class EndpointOutsideGraphError(ValueError):
    """Raised when an endpoint is too far from the pedestrian network."""


class GraphNodeData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class GraphEdgeData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_id: str = Field(alias="from", min_length=1, max_length=100)
    to_id: str = Field(alias="to", min_length=1, max_length=100)
    oneway: bool = False
    source_ref: str | None = None


class GraphProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_name: str
    source_url: str
    collected_at: str
    source_data_timestamp: str | None
    license: str


class CampusGraphData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nodes: list[GraphNodeData] = Field(min_length=1)
    edges: list[GraphEdgeData]
    provenance: GraphProvenance | None = None


@dataclass(frozen=True)
class RoutePlan:
    path: PathResult
    geometry_coordinates: tuple[tuple[float, float], ...]
    origin_snap_distance_meters: float
    destination_snap_distance_meters: float


@lru_cache(maxsize=1)
def load_graph(path: Path) -> PedestrianGraph:
    """Load and validate a graph file; restart the backend to reload changed graph data."""
    try:
        contents = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise GraphUnavailableError("Campus pedestrian graph has not been installed") from exc

    try:
        graph_data = CampusGraphData.model_validate(json.loads(contents))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise GraphDataError("Campus pedestrian graph is not valid JSON") from exc
    except ValidationError as exc:
        raise GraphDataError("Campus pedestrian graph does not match the required format") from exc

    nodes: dict[str, Node] = {}
    adjacency: dict[str, set[str]] = {}
    for node_data in graph_data.nodes:
        if node_data.id in nodes:
            raise GraphDataError(f"Duplicate graph node: {node_data.id}")
        nodes[node_data.id] = Node(node_data.id, node_data.latitude, node_data.longitude)
        adjacency[node_data.id] = set()

    for edge in graph_data.edges:
        if edge.from_id not in nodes or edge.to_id not in nodes:
            raise GraphDataError("Graph edge references an unknown node")
        if edge.from_id == edge.to_id:
            raise GraphDataError("Graph edges must connect two different nodes")
        adjacency[edge.from_id].add(edge.to_id)
        if not edge.oneway:
            adjacency[edge.to_id].add(edge.from_id)

    return PedestrianGraph(
        nodes=nodes,
        adjacency={node_id: tuple(sorted(neighbors)) for node_id, neighbors in adjacency.items()},
    )


def _snap_to_node(
    graph: PedestrianGraph, latitude: float, longitude: float, endpoint: str
) -> tuple[Node, float]:
    node, snap_distance = min(
        (
            (
                node,
                distance_meters(latitude, longitude, node.latitude, node.longitude),
            )
            for node in graph.nodes.values()
        ),
        key=lambda item: (item[1], item[0].id),
    )
    if snap_distance > MAX_SNAP_DISTANCE_METERS:
        raise EndpointOutsideGraphError(
            f"{endpoint} is more than {MAX_SNAP_DISTANCE_METERS:g} meters from the campus pedestrian network"
        )
    return node, snap_distance


def calculate_route(
    graph: PedestrianGraph,
    *,
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> RoutePlan | None:
    """Route between coordinates, snapping both endpoints to nearby graph nodes."""
    origin_node, origin_snap_distance = _snap_to_node(graph, *origin, "Origin")
    destination_node, destination_snap_distance = _snap_to_node(
        graph, *destination, "Destination"
    )
    path = astar_shortest_path(graph, origin_node.id, destination_node.id)
    if path is None:
        return None

    coordinates = tuple(
        (graph.nodes[node_id].longitude, graph.nodes[node_id].latitude)
        for node_id in path.node_ids
    )
    if len(coordinates) == 1:
        coordinates = (coordinates[0], coordinates[0])
    return RoutePlan(
        path=path,
        geometry_coordinates=coordinates,
        origin_snap_distance_meters=origin_snap_distance,
        destination_snap_distance_meters=destination_snap_distance,
    )