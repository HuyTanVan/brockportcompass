import { useCallback, useEffect, useRef, useState } from "react";

import { watchPosition } from "../services/geolocation";
import type { GeolocationErrorKind, GeolocationStatus, UserPosition } from "../types/location";

export interface UseGeolocationResult {
  status: GeolocationStatus;
  position: UserPosition | null;
  error: GeolocationErrorKind | null;
  /** Requests permission (if needed) and starts watchPosition. */
  start: () => void;
  /** Stops watching (clearWatch). The last known position is discarded. */
  stop: () => void;
}

/**
 * Tracks the device position with watchPosition while active.
 * Does nothing until start() is called, so permission is only requested on user action.
 * Tracking stops automatically when the component unmounts.
 */
export function useGeolocation(): UseGeolocationResult {
  const [status, setStatus] = useState<GeolocationStatus>("idle");
  const [position, setPosition] = useState<UserPosition | null>(null);
  const [error, setError] = useState<GeolocationErrorKind | null>(null);
  const stopRef = useRef<(() => void) | null>(null);
  const hasFixRef = useRef(false);

  const clear = useCallback(() => {
    stopRef.current?.();
    stopRef.current = null;
    hasFixRef.current = false;
  }, []);

  const stop = useCallback(() => {
    clear();
    setStatus("idle");
    setPosition(null);
    setError(null);
  }, [clear]);

  const start = useCallback(() => {
    clear();
    setError(null);
    setStatus("requesting");
    stopRef.current = watchPosition(
      (pos) => {
        hasFixRef.current = true;
        setPosition(pos);
        setError(null);
        setStatus("tracking");
      },
      (kind) => {
        // A timeout after we already have a fix is transient; keep the last fix and keep watching.
        if (kind === "timeout" && hasFixRef.current) return;
        clear();
        setError(kind);
        setStatus("error");
      },
    );
  }, [clear]);

  useEffect(() => clear, [clear]);

  return { status, position, error, start, stop };
}
