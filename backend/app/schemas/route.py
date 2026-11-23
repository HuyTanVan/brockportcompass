"""Pydantic schemas for POST /api/v1/routes."""

import uuid
from typing import Literal

from pydantic import BaseModel

from app.schemas.chat import Coordinates


class RouteRequest(BaseModel):
    origin: Coordinates
    destination_id: uuid.UUID


class LineString(BaseModel):
    type: Literal["LineString"] = "LineString"
    # GeoJSON coordinate order is [longitude, latitude].
    coordinates: list[tuple[float, float]]


class RouteResponse(BaseModel):
    destination_id: uuid.UUID
    geometry: LineString
    distance_meters: float
    explored_nodes: int
    origin_snap_distance_meters: float
    destination_snap_distance_meters: float