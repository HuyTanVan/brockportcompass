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

/**
 * The map can't be panned outside this box: campus plus the local businesses in the dataset
 * (Aldi in the south to UR Medicine in the north, College Suites in the west to Pizza Hut
 * in the east), with ~600 m of padding. Widen it if new places fall outside.
 * It is also the supported range for the device location (isInCampusRange).
 * Format: [[west, south], [east, north]].
 */
export const MAP_BOUNDS: [[number, number], [number, number]] = [
  [-77.978, 43.188],
  [-77.928, 43.229],
];

export function isInCampusRange({ latitude, longitude }: Coordinates): boolean {
  const [[west, south], [east, north]] = MAP_BOUNDS;
  return longitude >= west && longitude <= east && latitude >= south && latitude <= north;
}

/** Furthest zoom-out allowed; roughly the whole box on a laptop screen. */
export const MIN_ZOOM = 13.5;
export const MAX_ZOOM = 19;
