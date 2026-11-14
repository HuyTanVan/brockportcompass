# Destination data

## Current dataset

| | |
| --- | --- |
| Source | OpenStreetMap via the Overpass API (`overpass-api.de`) |
| License | ODbL — © OpenStreetMap contributors |
| Collected | 2026-11-11 |
| Area | 2 km radius around the SUNY Brockport campus (43.2097, -77.9519 — approximate search origin) |
| Query | `amenity` ∈ restaurant, cafe, fast_food, food_court, ice_cream, library (see `_query` in the raw file) |
| Records | 17 (16 food, 1 library); 1 element skipped (no name) |
| Human-verified | **0** — every record has `verified_at = null` and is shown as "Unverified" in the UI |

Below the README target of 30 verified destinations. To close the gap: verify existing
records, and add missing places (correct them in OSM upstream, or add a manually
collected source file with its own provenance).

### Known data issues to check

- Two separate `Pizza Hut` nodes (`osm:node/11957733307`, `osm:node/12571674334`) — two stores, or a duplicate in OSM?
- Only 3 of 17 records have opening hours; none have price data. These are stored as unknown, not guessed.
- Campus dining (`Brockway Hall`, `Harrison Dining Hall`) is mapped as `food_court` with no hours or cuisine.

## Layout

| Path | Contents |
| --- | --- |
| `raw/overpass_brockport_<date>.json` | Untouched Overpass export, plus `_collected_at`, `_query`, `_endpoint` |
| `processed/locations.json` | Records ready to import (output of `scripts.fetch_osm`) |
| `graph/` | Campus pedestrian graph (Phase 5) |

## Record provenance

Each processed record carries:

- `source_name`, `source_url` (link to the OSM object), `source_ref` (e.g. `osm:node/123`, unique — makes imports idempotent)
- `provenance.collected_at`, `provenance.source_data_timestamp` (OSM database timestamp)
- `provenance.verified_fields` (empty until a person checks the record), `provenance.missing_fields`
- `verified_at` — set only after direct human verification

Nothing is inferred: no prices, ratings, hours, or cuisines are invented. OSM opening
hours are kept verbatim as `{"format": "osm", "raw": "..."}`.

## Commands (run from the repo root)

```bash
docker compose exec backend python -m scripts.fetch_osm                 # fetch + process (retries with backoff)
docker compose exec backend python -m scripts.fetch_osm --from-raw /data/raw/overpass_brockport_2026-11-11.json
docker compose exec backend python -m scripts.import_locations          # upsert into the database
```

The public Overpass server is often at capacity (HTTP 502/504). The script retries with
exponential backoff; use `--endpoint` to point at another Overpass instance.
