import { useCallback, useEffect, useRef, useState } from "react";

import { distanceMeters } from "../components/Map/geo";
import { ApiError, getWalkingRoute } from "../services/api";
import type { Coordinates } from "../types/location";
import type { WalkingRoute } from "../types/route";

const AUTO_REROUTE_DISTANCE_METERS = 75;

export type RouteState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "loaded"; route: WalkingRoute; origin: Coordinates }
  | { status: "error"; message: string };

export interface RouteActions {
  state: RouteState;
  findRoute: (destinationId: string, origin: Coordinates) => void;
  resetOrigin: () => void;
  clear: () => void;
}

function routeErrorText(error: unknown): string {
  if (error instanceof ApiError) {
    return error.detail ?? `Route request failed with status ${error.status}.`;
  }
  if (error instanceof Error) {
    return error.message || "Couldn't calculate a walking route.";
  }
  return String(error);
}

export function useRoute(position: Coordinates | null = null): RouteActions {
  const [state, setState] = useState<RouteState>({ status: "idle" });
  const [destinationId, setDestinationId] = useState<string | null>(null);
  const [originResetToken, setOriginResetToken] = useState(0);
  const controllerRef = useRef<AbortController | null>(null);
  const lastOriginRef = useRef<Coordinates | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const requestRoute = useCallback((destinationId: string, origin: Coordinates) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ status: "loading" });

    getWalkingRoute({ destination_id: destinationId, origin }, controller.signal)
      .then((route) => {
        if (!controller.signal.aborted) {
          setState({ status: "loaded", route, origin });
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: "error", message: routeErrorText(error) });
        }
      })
      .finally(() => {
        if (controllerRef.current === controller) controllerRef.current = null;
      });
  }, []);

  const findRoute = useCallback(
    (id: string, origin: Coordinates) => {
      setDestinationId(id);
      lastOriginRef.current = origin;
      requestRoute(id, origin);
    },
    [requestRoute],
  );

  const resetOrigin = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    lastOriginRef.current = null;
    setOriginResetToken((token) => token + 1);
    setState({ status: "idle" });
  }, []);

  const clear = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    lastOriginRef.current = null;
    setDestinationId(null);
    setState({ status: "idle" });
  }, []);

  const latitude = position?.latitude;
  const longitude = position?.longitude;
  useEffect(() => {
    if (!destinationId || latitude == null || longitude == null) return;

    const origin = { latitude, longitude };
    const lastOrigin = lastOriginRef.current;
    if (
      lastOrigin &&
      distanceMeters(lastOrigin, origin) < AUTO_REROUTE_DISTANCE_METERS
    ) {
      return;
    }

    lastOriginRef.current = origin;
    requestRoute(destinationId, origin);
  }, [destinationId, latitude, longitude, originResetToken, requestRoute]);

  return { state, findRoute, resetOrigin, clear };
}
