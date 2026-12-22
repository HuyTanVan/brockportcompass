/** Backend API client. */

import type { ChatRequest, ChatResponse } from "../types/chat";
import type { Destination } from "../types/destination";
import type { Coordinates } from "../types/location";
import type { MenuCalendarData, MenuLocation } from "../types/menu";
import type { RecommendationRequest, RecommendationResponse } from "../types/recommendation";
import type { RouteRequest, WalkingRoute } from "../types/route";

const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export interface HealthResponse {
  status: "ok" | "degraded";
  environment: string;
  database: "ok" | "unavailable";
  postgis_version: string | null;
}

/** A non-2xx response. `detail` is the backend's error message when it sent one. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string | null,
    path: string,
  ) {
    super(`Request to ${path} failed with status ${status}`);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let detail: string | null = null;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // body wasn't JSON
    }
    throw new ApiError(response.status, detail, path);
  }
  return (await response.json()) as T;
}

export function sendChat(body: ChatRequest, signal?: AbortSignal): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function getRecommendations(
  body: RecommendationRequest,
  signal?: AbortSignal,
): Promise<RecommendationResponse> {
  return request<RecommendationResponse>("/recommendations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function getWalkingRoute(body: RouteRequest, signal?: AbortSignal): Promise<WalkingRoute> {
  return request<WalkingRoute>("/routes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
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

export function getLocation(id: string, signal?: AbortSignal): Promise<Destination> {
  return request<Destination>(`/locations/${encodeURIComponent(id)}`, { signal });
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

export function listMenuLocations(signal?: AbortSignal): Promise<MenuLocation[]> {
  return request<MenuLocation[]>("/menus/locations", { signal });
}

export function getMenuCalendar(
  locationId: string,
  startDate: string,
  endDate: string,
  signal?: AbortSignal,
): Promise<MenuCalendarData> {
  const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
  return request<MenuCalendarData>(
    `/menus/${encodeURIComponent(locationId)}?${params}`,
    { signal },
  );
}
