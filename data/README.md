# Destination data

## Current dataset

| | |
| --- | --- |
| Source | OpenStreetMap via the Overpass API (`overpass-api.de`) |
| License | ODbL — © OpenStreetMap contributors |
| Collected | 2026-11-17 (first import 2026-11-11) |
| Area | 2 km radius around the SUNY Brockport campus (43.2097, -77.9519 — approximate search origin) |
| Query | food (`amenity` restaurant, cafe, fast_food, food_court, ice_cream), `amenity=library`, services (`amenity` bank, atm, post_office, pharmacy, clinic; `shop` chemist, supermarket, convenience), recreation (`leisure` sports_centre, fitness_centre, stadium), named `building=university` / `building=dormitory` — see `_query` in the raw file |
| Records | 69: 16 food, 1 library, 14 service, 3 recreation, 20 campus_building, 15 residence; 1 element skipped (no name) |
| Human-verified | **71 of 73** (2026-11-17) — checked by hand against the campus map, basc1.org, official store pages and business listings (see `manual/`). Not verified: Burlingame House, College Suites |

`residence` and `campus_building` records are mapped for search and routing, but they are never
recommended for a `general` request (`NOT_DESTINATIONS` in `recommendation/filters.py`).

The README target of 30 verified destinations is met. Manual data lives in
[`manual/campus_verification_filled.csv`](manual/README.md) and is merged onto the OSM records by
`scripts.apply_manual`. Two duplicate OSM points were dropped (second Pizza Hut node, Briggs Hall node).

"Verified" means a person checked the record against the cited source on `date_checked`. It
doesn't mean every field is known: missing hours or prices stay unknown. Several hours come from
third-party listings and are flagged in each record's `notes`.

### Known data issues

- Some opening hours are only partly known. Unconfirmed days are written as `unknown` (e.g. `Fr-Su unknown`), so they aren't read as closed.
- Hours with seasonal or holiday exceptions (Thanksgiving week, semester breaks) are kept in `notes`, not in `hours`. The parser does not support dates.
- Food places inside campus buildings (Jitterbugs, The Square, Subway, Raj Madan Cafe, The Nest, TRAX) were added as separate manual records (`source_ref` `manual:*`). They use the coordinates of their building, so their pins sit on top of the building pin.

## Layout

| Path | Contents |
| --- | --- |
| `raw/overpass_brockport_<date>.json` | Untouched Overpass export, plus `_collected_at`, `_query`, `_endpoint` |
| `processed/locations.json` | Records ready to import (output of `scripts.fetch_osm`) |
| `manual/campus_verification_filled.csv` | Hand-collected hours, prices, accessibility, study spaces, services |
| `processed/locations_verified.json` | OSM records merged with the manual CSV (output of `scripts.apply_manual`); imported by default |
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
docker compose exec backend python -m scripts.apply_manual              # merge manual CSV → locations_verified.json
docker compose exec backend python -m scripts.import_locations --prune  # upsert into the database; delete dropped records
```

The public Overpass server is often at capacity (HTTP 502/504). The script retries with
exponential backoff; use `--endpoint` to point at another Overpass instance.
