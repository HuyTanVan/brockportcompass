# Phase 2 — Destination dataset and database

**Status:** In progress, code written but **not committed yet** · **Branch:** `phase-2-dataset-db` · **Started:** 2026-11-11

## Goal

Nearby search returns real stored destinations in distance order, and the
frontend shows them.

## What was built

### Data collection (`data/`, `backend/scripts/`)

- `scripts/fetch_osm.py`: queries OpenStreetMap through the Overpass API for food places and libraries within 2 km of campus. Retries with backoff (public Overpass often returns 502/504). `--from-raw FILE` re-processes a saved export.
- `services/locations/osm.py`: turns raw Overpass elements into records (ways use their center point; unnamed elements are skipped).
- Output:
  - `data/raw/overpass_brockport_2026-11-11.json`: untouched export + query metadata.
  - `data/processed/locations.json`: **17 records** (16 food, 1 library); 1 element skipped (no name).
- `data/README.md` documents the source, license (ODbL), provenance fields and known data issues.

### Database

- Models: `models/location.py` (`Location`), `models/feedback.py` (`RecommendationFeedback`, for later phases).
- Migration `alembic/versions/0001_create_locations_and_feedback.py`:
  - enables PostGIS
  - `locations` with a `geography(POINT, 4326)` column + **GiST spatial index** + category index
  - `recommendation_feedback` (session ID only, no personal data; feedback is one of selected/dismissed/helpful/not_helpful)
- `services/locations/importer.py` + `scripts/import_locations.py`: upsert keyed on `source_ref`, so re-importing is safe.

### API (`api/routes/locations.py`, `services/locations/location_service.py`)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/locations?category=&limit=&offset=` | List (sorted by name), with total count |
| `GET /api/v1/locations/nearby?latitude=&longitude=&radius_meters=&category=&limit=` | Within radius (default 1500 m, max 10 km), nearest first, includes `distance_meters` |
| `GET /api/v1/locations/{id}` | One destination, 404 if missing |

PostGIS computes the distances (`ST_DWithin` + `ST_Distance` on geography). They are straight-line, not walking distance.

### Frontend

- `types/destination.ts`, `services/api.ts` (`listLocations`, `getNearbyLocations`).
- `hooks/useDestinations.ts`: loads nearby destinations (2 km) when there is a position, or all of them when there isn't. It only re-queries after the user moves at least 75 m, so GPS jitter doesn't spam the API.
- `RecommendationCard/DestinationList.tsx`: sidebar list; click to select.
- `CampusMap.tsx`: destinations drawn as a circle layer; clicking a point selects it (kept in sync with the list).

### Config

- `docker-compose.yml`: `./data` mounted at `/data` in the backend (`DATA_DIR`), and a separate `brockportai_test` database (`TEST_DATABASE_URL`) so integration tests never touch real data.
- `requirements.txt`: added GeoAlchemy2 0.16.0.

### Weekly menu (2026-12-24)

- The month calendar is replaced by a fixed Monday to Sunday menu.
- It always shows the imported week of November 2 to 8, 2026. The dates are in `WEEK` in `MenuCalendar.tsx`.
- The public menu editor (from `menu-editor`) stays. It now edits the days of the fixed week.
- The database and the menu API still store menus by date, so real weekly menus are possible later.

### Campus events (2026-12-24)

- New Events tab and `GET /api/v1/events`. The data comes from the public Engage feed, with a 15 minute cache in memory. There is no database table.
- The coordinates in the feed are wrong for some events. The code matches the place text to our `locations` table instead (`PLACE_ALIASES` in `services/events/service.py`).
- Tower Fine Arts Center was missing, so it is now a row in the manual CSV. Its position is from OpenStreetMap. It is not verified by hand.
- The list shows events for the next 180 days. The chat cannot answer questions about events yet.
- The Debug filters panel is removed from the frontend. `POST /api/v1/recommendations` stays.

## Key decisions

- **OSM as the source, with nothing invented.** No prices, ratings, hours or cuisines are guessed. OSM opening hours are stored verbatim (`{"format": "osm", "raw": "..."}`).
- **Provenance on every record** (`source_name`, `source_url`, `source_ref`, `provenance`, `verified_at`). `verified` is true only when a person has checked the record; the UI labels unchecked ones "Unverified".
- **Geography type** (not geometry) so distances come out in meters directly.
- The feedback table is created now so the schema is settled before Phases 3 and 4.

## How to verify

```bash
docker compose up --build
docker compose exec backend python -m scripts.import_locations
# http://localhost:8000/api/v1/locations/nearby?latitude=43.2097&longitude=-77.9519
#   -> results sorted by distance_meters
# http://localhost:5173 -> points on the map + list in the sidebar
docker compose exec backend pytest
docker compose exec frontend npm test
```

## Tests

- `tests/integration/test_locations_api.py` (runs against `brockportai_test`): nearby is in distance order; radius/category/limit respected; empty result; list and get; import is idempotent and updates; invalid params rejected.
- `tests/unit/test_osm_processing.py`: only source facts kept; opening hours preserved raw; ways use center coordinates; unusable elements skipped.
- `frontend/src/hooks/useDestinations.test.ts`: lists all with no origin; queries nearby and ignores small movements; reports errors.

> 2026-11-13: all passing. Backend 12/12 (`pytest`), frontend 14/14 (`npm test`), `tsc --noEmit` clean.
> Running app checked: health `ok` (PostGIS 3.4.3), 17 records imported, nearby search from campus center returns Drake Memorial Library (58 m), Brockway Hall (311 m), Harrison Dining Hall (343 m).

## Open items (before closing Phase 2)

- [ ] Confirm the markers show on the map in the running app, then tick "Display database locations as map markers" in the root README.
- [ ] **Check destinations by hand**: 0 of 17 checked; the README target is 30 verified. See `data/README.md`.
- [ ] Known data issues: two `Pizza Hut` nodes (two stores or a duplicate?); only 3 of 17 have hours and none have prices; campus dining halls have no hours or cuisine.
- [ ] `data.txt` in the repo root is empty and untracked. Delete it or decide what it's for.
- [x] Run all tests and commit.

## Next

Phase 3, the recommendation baseline: Pydantic schemas, category and hard-constraint filters, distance-only baseline, weighted ranking with scores and reason codes, unit tests.
