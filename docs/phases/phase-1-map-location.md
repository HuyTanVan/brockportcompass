# Phase 1 — Map and location

**Status:** Done · **Commit:** `3877316` "Phase 1: map and location" · **Date:** 2026-11-11

## Goal

The map shows the user's location after permission is granted, and handles
denied permission without crashing.

## What was built

- **Map**: `components/Map/CampusMap.tsx` using MapLibre GL (4.7.1).
  - Tiles: OpenFreeMap "liberty" style (free, no API key); override with `VITE_MAP_STYLE_URL` (`mapConfig.ts`).
  - Starts centered on SUNY Brockport (≈ 43.2097, -77.9519, zoom 15.5); zooms to 17 on the user.
  - User marker + GPS accuracy circle (`geo.ts`: `circlePolygon`, `distanceMeters`).
- **Geolocation**
  - `services/geolocation.ts`: wraps `watchPosition` (high accuracy, 15 s timeout, 5 s max age) and returns a stop function that calls `clearWatch`; maps errors to friendly messages.
  - `hooks/useGeolocation.ts`: `start()` / `stop()`; does not ask for permission until `start()` is called.
- **Fallbacks / UI**
  - `LocationPermission/LocationPanel.tsx`: use GPS, pick a location manually on the map, or clear it.
  - GPS position wins while active; otherwise the manual position is used (`App.tsx`).
  - `NavigationControls/RecenterButton.tsx`, `StatusBadge.tsx`.
- Types in `types/location.ts`; test helper `test/fakeGeolocation.ts`.

### Campus range check (2026-12-24)

- The app uses a device location only if it is inside `MAP_BOUNDS`. Outside it, location sharing stops and a popup offers "Pick on map".
- The "Location details" section (source, coordinates, accuracy) is removed from the location panel.

## Key decisions

- Location is only requested on user action, never on page load.
- A timeout **after** a first fix is treated as temporary (keep the last fix, keep watching); a timeout **before** any fix is shown as an error.
- An insecure context (not HTTPS, not localhost) is detected and reported without calling the API.
- `stop()` clears the watch **and** discards the last position.

## How to verify

1. `docker compose up`, open http://localhost:5173.
2. Click "use my location" and allow it: the marker and accuracy circle appear and the map follows.
3. Deny permission: an error message shows and the app still works; pick a spot on the map instead.

## Tests

- `hooks/useGeolocation.test.ts`: no request before `start()`, tracks updates, permission denied stops watching, timeout before/after first fix, `stop()` clears watch and position, clears on unmount, insecure context.
- `components/Map/geo.test.ts`: circle polygon is closed and ~radius from center; distance is 0 for the same point; ~111.2 km per degree of latitude.

Run: `docker compose exec frontend npm test`

## Open items

- None for this phase.
