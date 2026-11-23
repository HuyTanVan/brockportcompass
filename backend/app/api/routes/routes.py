"""Walking route endpoint backed by the local campus pedestrian graph."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.schemas.route import LineString, RouteRequest, RouteResponse
from app.services.locations import location_service
from app.services.routing.astar import PedestrianGraph
from app.services.routing.routing_service import (
    EndpointOutsideGraphError,
    GraphDataError,
    GraphUnavailableError,
    calculate_route,
    load_graph,
)

router = APIRouter(prefix="/routes", tags=["routes"])


def get_graph() -> PedestrianGraph:
    settings = get_settings()
    graph_path = settings.data_dir / "graph" / "campus_pedestrian.json"
    try:
        return load_graph(graph_path)
    except (GraphUnavailableError, GraphDataError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("", response_model=RouteResponse)
def create_route(
    request: RouteRequest,
    db: Annotated[Session, Depends(get_db)],
    graph: Annotated[PedestrianGraph, Depends(get_graph)],
) -> RouteResponse:
    destination = location_service.get_location(db, request.destination_id)
    if destination is None:
        raise HTTPException(status_code=404, detail="Destination not found")

    try:
        route = calculate_route(
            graph,
            origin=(request.origin.latitude, request.origin.longitude),
            destination=(destination.latitude, destination.longitude),
        )
    except EndpointOutsideGraphError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if route is None:
        raise HTTPException(status_code=404, detail="No walking route exists on the campus graph")

    return RouteResponse(
        destination_id=destination.id,
        geometry=LineString(coordinates=list(route.geometry_coordinates)),
        distance_meters=route.path.distance_meters,
        explored_nodes=route.path.explored_nodes,
        origin_snap_distance_meters=route.origin_snap_distance_meters,
        destination_snap_distance_meters=route.destination_snap_distance_meters,
    )