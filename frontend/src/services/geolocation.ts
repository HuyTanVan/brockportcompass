/** Thin, typed wrapper around the browser Geolocation API. */

import type { GeolocationErrorKind, UserPosition } from "../types/location";

const WATCH_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 15_000,
  maximumAge: 5_000,
};

/** Returns why geolocation can't be used in this browser context, or null if it can. */
export function geolocationUnavailableReason(): GeolocationErrorKind | null {
  if (typeof window === "undefined" || !("geolocation" in navigator)) return "unsupported";
  // Browsers only expose geolocation on secure origins (HTTPS or localhost).
  if (!window.isSecureContext) return "insecure_context";
  return null;
}

/** Maps a GeolocationPositionError code to our error kind. */
export function toErrorKind(code: number): GeolocationErrorKind {
  switch (code) {
    case 1: // PERMISSION_DENIED
      return "permission_denied";
    case 3: // TIMEOUT
      return "timeout";
    default: // 2: POSITION_UNAVAILABLE, or anything unexpected
      return "position_unavailable";
  }
}

export function toUserPosition(position: GeolocationPosition): UserPosition {
  return {
    latitude: position.coords.latitude,
    longitude: position.coords.longitude,
    accuracyMeters: position.coords.accuracy,
    timestamp: position.timestamp,
    source: "gps",
  };
}

/**
 * Starts watching the device position. Updates arrive whenever the browser decides —
 * not at a fixed interval. Returns a function that stops watching (clearWatch).
 */
export function watchPosition(
  onPosition: (position: UserPosition) => void,
  onError: (kind: GeolocationErrorKind) => void,
): () => void {
  const reason = geolocationUnavailableReason();
  if (reason) {
    onError(reason);
    return () => {};
  }
  const id = navigator.geolocation.watchPosition(
    (pos) => onPosition(toUserPosition(pos)),
    (err) => onError(toErrorKind(err.code)),
    WATCH_OPTIONS,
  );
  return () => navigator.geolocation.clearWatch(id);
}

export const GEOLOCATION_ERROR_MESSAGES: Record<GeolocationErrorKind, string> = {
  permission_denied:
    "Location permission was denied. You can allow it in your browser settings, or pick your location on the map.",
  position_unavailable: "Your location is currently unavailable. Try again, or pick your location on the map.",
  timeout: "Getting your location took too long. Try again, or pick your location on the map.",
  unsupported: "This browser does not support location services. Pick your location on the map instead.",
  insecure_context:
    "Location is only available over HTTPS or on localhost. Pick your location on the map instead.",
};
