import type { Coordinates } from "../../types/location";

/**
 * Map style URL. Defaults to OpenFreeMap (free, no API key, OpenStreetMap data).
 * Override with VITE_MAP_STYLE_URL to use a different tile provider.
 */
export const MAP_STYLE_URL: string =
  import.meta.env.VITE_MAP_STYLE_URL || "https://tiles.openfreemap.org/styles/liberty";

/**
 * Initial map view: approximately the center of the SUNY Brockport campus.
 * This is only a viewport center, not a destination record.
 */
export const CAMPUS_CENTER: Coordinates = { latitude: 43.2097, longitude: -77.9519 };
export const CAMPUS_ZOOM = 15.5;
export const USER_ZOOM = 17;
