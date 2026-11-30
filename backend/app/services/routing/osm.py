"""Convert an Overpass export into the local campus pedestrian graph format."""

import math
from typing import Any

WALKABLE_HIGHWAYS = frozenset(
    {
        "cycleway",
        "footway",
        "living_street",
        "path",
        "pedestrian",
        "residential",
        "service",
        "steps",
        "track",
        "unclassified",
    }
)
_FOOT_ALLOWED = frozenset({"yes", "designated", "permissive", "destination"})
_FOOT_DISALLOWED = frozenset({"no", "private", "use_sidepath"})
_ONEWAY_VALUES = frozenset({"yes", "1", "true"})
_LICENSE = "ODbL — © OpenStreetMap contributors"
OVERPASS_QUERY_TEMPLATE = (
    "[out:json][timeout:90];"
    "way(around:{radius},{lat},{lng})"
    f'["highway"~"^({"|".join(sorted(WALKABLE_HIGHWAYS))})$"];'
    "out body;>;out skel qt;"
)


class PedestrianGraphImportError(ValueError):
    """Raised when an Overpass export cannot produce a complete walk graph."""


def _osm_ref(element_type: str, element_id: Any) -> str:
    if not isinstance(element_id, (int, str)) or isinstance(element_id, bool):
        raise PedestrianGraphImportError(f"Invalid OSM {element_type} ID")
    return f"osm:{element_type}/{element_id}"


def _node_coordinates(elements: list[dict[str, Any]]) -> dict[str, tuple[float, float]]:
    coordinates: dict[str, tuple[float, float]] = {}
    for element in elements:
        if element.get("type") != "node":
            continue
        node_ref = _osm_ref("node", element.get("id"))
        try:
            latitude = float(element["lat"])
            longitude = float(element["lon"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PedestrianGraphImportError(f"Node {node_ref} has no valid coordinates") from exc
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            raise PedestrianGraphImportError(f"Node {node_ref} has out-of-range coordinates")
        coordinate = (latitude, longitude)
        if node_ref in coordinates and coordinates[node_ref] != coordinate:
            raise PedestrianGraphImportError(f"Conflicting coordinates for {node_ref}")
        coordinates[node_ref] = coordinate
    return coordinates


def _foot_direction(tags: dict[str, str]) -> tuple[bool, bool]:
    """Return (oneway, reverse) using only pedestrian-specific direction tags."""
    direction = tags.get("oneway:foot", "").lower()
    if direction == "-1":
        return True, True
    return direction in _ONEWAY_VALUES, False


def _walkable(tags: dict[str, str]) -> bool:
    if tags.get("highway") not in WALKABLE_HIGHWAYS:
        return False
    foot_access = tags.get("foot", "").lower()
    if foot_access in _FOOT_DISALLOWED:
        return False
    if tags.get("access", "").lower() in {"no", "private"}:
        return foot_access in _FOOT_ALLOWED
    return True


def process_pedestrian_graph(
    export: dict[str, Any], *, collected_at: str
) -> tuple[dict[str, Any], dict[str, int]]:
    """Build graph nodes and adjacent-way edges from a complete Overpass export."""
    elements = export.get("elements", [])
    if not isinstance(elements, list):
        raise PedestrianGraphImportError("Overpass export elements must be a list")
    coordinates_by_ref = _node_coordinates(elements)
    graph_nodes: dict[str, dict[str, Any]] = {}
    graph_edges: dict[tuple[str, str, bool], dict[str, Any]] = {}
    included_ways = 0
    skipped_ways = 0

    ways = sorted(
        (element for element in elements if element.get("type") == "way"),
        key=lambda element: str(element.get("id", "")),
    )
    for way in ways:
        tags = way.get("tags", {})
        if not isinstance(tags, dict) or not _walkable(tags):
            skipped_ways += 1
            continue

        node_ids = way.get("nodes")
        if not isinstance(node_ids, list) or len(node_ids) < 2:
            skipped_ways += 1
            continue
        node_refs = [_osm_ref("node", node_id) for node_id in node_ids]
        missing = [node_ref for node_ref in node_refs if node_ref not in coordinates_by_ref]
        if missing:
            raise PedestrianGraphImportError(
                f"Way {_osm_ref('way', way.get('id'))} references missing nodes: {', '.join(missing)}"
            )

        oneway, reverse = _foot_direction(tags)
        if reverse:
            node_refs.reverse()
        way_ref = _osm_ref("way", way.get("id"))
        way_edge_count = 0
        for from_ref, to_ref in zip(node_refs, node_refs[1:]):
            if from_ref == to_ref:
                continue
            from_latitude, from_longitude = coordinates_by_ref[from_ref]
            to_latitude, to_longitude = coordinates_by_ref[to_ref]
            graph_nodes[from_ref] = {
                "id": from_ref,
                "latitude": from_latitude,
                "longitude": from_longitude,
            }
            graph_nodes[to_ref] = {
                "id": to_ref,
                "latitude": to_latitude,
                "longitude": to_longitude,
            }
            edge_key = (from_ref, to_ref, oneway)
            graph_edges.setdefault(
                edge_key,
                {"from": from_ref, "to": to_ref, "oneway": oneway, "source_ref": way_ref},
            )
            way_edge_count += 1
        if way_edge_count:
            included_ways += 1
        else:
            skipped_ways += 1

    if not graph_nodes or not graph_edges:
        raise PedestrianGraphImportError("No pedestrian ways with usable nodes were found")

    provenance = {
        "source_name": "OpenStreetMap",
        "source_url": "https://www.openstreetmap.org/",
        "collected_at": collected_at,
        "source_data_timestamp": export.get("osm3s", {}).get("timestamp_osm_base"),
        "license": _LICENSE,
    }
    graph = {
        "nodes": sorted(graph_nodes.values(), key=lambda node: node["id"]),
        "edges": [
            graph_edges[key]
            for key in sorted(graph_edges)
        ],
        "provenance": provenance,
    }
    return graph, {
        "included_ways": included_ways,
        "skipped_ways": skipped_ways,
        "nodes": len(graph_nodes),
        "edges": len(graph_edges),
    }
