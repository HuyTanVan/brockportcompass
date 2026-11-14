/** Backend API client. */

import type { Destination } from "../types/destination";
import type { Coordinates } from "../types/location";

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface HealthResponse {
  status: "ok" | "degraded";
  environment: string;
  database: "ok" | "unavailable";
  postgis_version: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed with status ${response.status}`);
  }
  return (await response.json()) as T;
}

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return request<HealthResponse>("/health", { signal });
}

export interface LocationListResponse {
  items: Destination[];
  total: number;
}

export interface NearbyResponse {
  items: Destination[];
  radius_meters: number;
}

export function listLocations(signal?: AbortSignal, limit = 200): Promise<LocationListResponse> {
  return request<LocationListResponse>(`/locations?limit=${limit}`, { signal });
}

export function getNearbyLocations(
  coords: Coordinates,
  radiusMeters: number,
  signal?: AbortSignal,
  limit = 50,
): Promise<NearbyResponse> {
  const params = new URLSearchParams({
    latitude: coords.latitude.toFixed(6),
    longitude: coords.longitude.toFixed(6),
    radius_meters: String(radiusMeters),
    limit: String(limit),
  });
  return request<NearbyResponse>(`/locations/nearby?${params}`, { signal });
}
