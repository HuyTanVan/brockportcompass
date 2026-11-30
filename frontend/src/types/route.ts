import type { Coordinates } from "./location";

export interface RouteRequest {
  origin: Coordinates;
  destination_id: string;
}

export interface WalkingRoute {
  destination_id: string;
  geometry: {
    type: "LineString";
    coordinates: [longitude: number, latitude: number][];
  };
  distance_meters: number;
  explored_nodes: number;
  origin_snap_distance_meters: number;
  destination_snap_distance_meters: number;
}
