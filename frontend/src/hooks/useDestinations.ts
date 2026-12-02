import { useEffect, useRef, useState } from "react";

import { distanceMeters } from "../components/Map/geo";
import { getNearbyLocations, listLocations } from "../services/api";
import type { Destination } from "../types/destination";
import type { Coordinates } from "../types/location";

export const NEARBY_RADIUS_METERS = 2_000;
/** GPS jitters; only re-query once the user has moved this far. */
const REFETCH_DISTANCE_METERS = 75;

export type DestinationsState =
  | { status: "loading"; items: Destination[] }
  | { status: "loaded"; items: Destination[]; mode: "nearby" | "all" }
  | { status: "error"; items: Destination[]; message: string };

/**
 * Loads destinations near `origin` (sorted by distance), or all destinations when there's no origin.
 */
export function useDestinations(origin: Coordinates | null, enabled = true): DestinationsState {
  const [state, setState] = useState<DestinationsState>({ status: "loading", items: [] });
  const lastOriginRef = useRef<Coordinates | null>(origin);
  const [queryOrigin, setQueryOrigin] = useState<Coordinates | null>(origin);

  // Debounce small movements so GPS jitter doesn't spam the API.
  useEffect(() => {
    const last = lastOriginRef.current;
    if (origin === null) {
      if (last !== null) {
        lastOriginRef.current = null;
        setQueryOrigin(null);
      }
      return;
    }
    if (last === null || distanceMeters(last, origin) >= REFETCH_DISTANCE_METERS) {
      lastOriginRef.current = origin;
      setQueryOrigin(origin);
    }
  }, [origin]);

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    setState((s) => ({ status: "loading", items: s.items }));
    const load = queryOrigin
      ? getNearbyLocations(queryOrigin, NEARBY_RADIUS_METERS, controller.signal).then((r) => ({
          items: r.items,
          mode: "nearby" as const,
        }))
      : listLocations(controller.signal).then((r) => ({ items: r.items, mode: "all" as const }));

    load
      .then(({ items, mode }) => setState({ status: "loaded", items, mode }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setState((s) => ({
          status: "error",
          items: s.items,
          message: err instanceof Error ? err.message : String(err),
        }));
      });
    return () => controller.abort();
  }, [enabled, queryOrigin]);

  return state;
}
