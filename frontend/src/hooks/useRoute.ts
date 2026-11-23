import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, getWalkingRoute } from "../services/api";
import type { Coordinates } from "../types/location";
import type { WalkingRoute } from "../types/route";

export type RouteState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "loaded"; route: WalkingRoute; origin: Coordinates }
  | { status: "error"; message: string };

export interface RouteActions {
  state: RouteState;
  findRoute: (destinationId: string, origin: Coordinates) => void;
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

export function useRoute(): RouteActions {
  const [state, setState] = useState<RouteState>({ status: "idle" });
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const findRoute = useCallback((destinationId: string, origin: Coordinates) => {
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

  const clear = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState({ status: "idle" });
  }, []);

  return { state, findRoute, clear };
}
