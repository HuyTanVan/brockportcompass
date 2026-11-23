"""A* search over a weighted campus pedestrian graph."""

import heapq
import math
from dataclasses import dataclass
from typing import Mapping

EARTH_RADIUS_METERS = 6_371_000


@dataclass(frozen=True)
class Node:
    id: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class PedestrianGraph:
    nodes: Mapping[str, Node]
    adjacency: Mapping[str, tuple[str, ...]]


@dataclass(frozen=True)
class PathResult:
    node_ids: tuple[str, ...]
    distance_meters: float
    explored_nodes: int


def distance_meters(
    latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float
) -> float:
    """Return great-circle distance between two WGS84 coordinates."""
    lat_a, lat_b = math.radians(latitude_a), math.radians(latitude_b)
    lat_delta = lat_b - lat_a
    lon_delta = math.radians(longitude_b - longitude_a)
    haversine = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin(lon_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(min(1.0, math.sqrt(haversine)))


def astar_shortest_path(
    graph: PedestrianGraph, start_id: str, goal_id: str
) -> PathResult | None:
    """Find a shortest walking path; return None if the graph has no such path."""
    if start_id not in graph.nodes or goal_id not in graph.nodes:
        raise ValueError("start_id and goal_id must exist in the graph")

    goal = graph.nodes[goal_id]
    start = graph.nodes[start_id]
    distances = {start_id: 0.0}
    previous: dict[str, str] = {}
    initial_heuristic = distance_meters(
        start.latitude, start.longitude, goal.latitude, goal.longitude
    )
    frontier: list[tuple[float, float, str]] = [(initial_heuristic, 0.0, start_id)]
    explored_nodes = 0

    while frontier:
        _, current_distance, current_id = heapq.heappop(frontier)
        if current_distance != distances.get(current_id):
            continue

        explored_nodes += 1
        if current_id == goal_id:
            path = [goal_id]
            while path[-1] != start_id:
                path.append(previous[path[-1]])
            path.reverse()
            return PathResult(tuple(path), current_distance, explored_nodes)

        current = graph.nodes[current_id]
        for neighbor_id in graph.adjacency[current_id]:
            neighbor = graph.nodes[neighbor_id]
            candidate_distance = current_distance + distance_meters(
                current.latitude,
                current.longitude,
                neighbor.latitude,
                neighbor.longitude,
            )
            if candidate_distance >= distances.get(neighbor_id, math.inf):
                continue

            distances[neighbor_id] = candidate_distance
            previous[neighbor_id] = current_id
            heuristic = distance_meters(
                neighbor.latitude, neighbor.longitude, goal.latitude, goal.longitude
            )
            heapq.heappush(
                frontier,
                (candidate_distance + heuristic, candidate_distance, neighbor_id),
            )

    return None