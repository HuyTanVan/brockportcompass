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
| `raw/overpass_brockport_pedestrian_<date>.json` | Untouched pedestrian-way export and its acquisition metadata |
| `processed/locations.json` | Records ready to import (output of `scripts.fetch_osm`) |
| `manual/campus_verification_filled.csv` | Hand-collected hours, prices, accessibility, study spaces, services |
| `manual/brockport menus - Brockport Dining Hall.csv` | Brockway Hall menu spreadsheet export |
| `manual/brockport menus - Harrison Dining Hall.csv` | Harrison Dining Hall menu spreadsheet export |
| `manual/brockport menus - The Square at the Union.csv` | The Square menu spreadsheet export |
| `manual/brockport menus - TRAX.csv` | TRAX menu spreadsheet export |
| `processed/locations_verified.json` | OSM records merged with the manual CSV (output of `scripts.apply_manual`); imported by default |
| `graph/campus_pedestrian.json` | Processed local graph loaded by the A* route API |

### Current pedestrian graph snapshot

- Collected: 2026-11-23; OSM data timestamp: `2026-11-23T18:09:07Z`.
- Processed: 1,545 ways, 7,665 nodes, and 8,475 edges; 59 ways skipped.
- Connectivity check: 38 weak components; the largest contains 7,223 nodes.
- Route smoke test from the campus center reached 71 of 73 stored destinations.
  Cooper Hall and Holmes Hall currently have no path from that origin.

The disconnected results need map inspection; do not add artificial edges to
make them reachable.

## Pedestrian graph

`scripts.fetch_pedestrian_graph` follows the same acquisition pattern as
`scripts.fetch_osm`: it saves the untouched Overpass response with collection
time, query, and endpoint metadata, then writes the processed graph. The backend
loads `graph/campus_pedestrian.json` relative to `DATA_DIR`. Its JSON contains
non-empty `nodes` and `edges` arrays:

```json
{
  "nodes": [
    {"id": "osm:node/123", "latitude": 43.2097, "longitude": -77.9519},
    {"id": "osm:node/124", "latitude": 43.2098, "longitude": -77.9518},
    {"id": "osm:node/125", "latitude": 43.2099, "longitude": -77.9517}
  ],
  "edges": [
    {"from": "osm:node/123", "to": "osm:node/124", "oneway": false, "source_ref": "osm:way/456"},
    {"from": "osm:node/124", "to": "osm:node/125", "oneway": true, "source_ref": "osm:way/457"}
  ],
  "provenance": {
    "source_name": "OpenStreetMap",
    "source_url": "https://www.openstreetmap.org/",
    "collected_at": "2026-11-23T12:00:00+00:00",
    "source_data_timestamp": "2026-11-23T11:00:00Z",
    "license": "ODbL — © OpenStreetMap contributors"
  }
}
```

Coordinates must be WGS 84 latitude/longitude. `provenance` records the source,
ODbL attribution, collection time, and OSM data timestamp; each edge's
`source_ref` identifies its OSM way. Each edge represents an actual
walkable segment; include intermediate way vertices as nodes so route geometry
doesn't cut across bends. Edges are bidirectional unless `oneway` is `true`.
Lengths are calculated from endpoint coordinates. The processor selects
footways, paths, pedestrian areas, steps, cycleways, and selected local roads;
it skips ways marked as inaccessible to pedestrians. It honors `oneway:foot`
but not vehicle-only `oneway` restrictions. OSM may still be incomplete or
inaccurate. The backend caches the graph until it is restarted.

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
docker compose exec backend python -m scripts.fetch_pedestrian_graph     # fetch + process pedestrian network
docker compose exec backend python -m scripts.fetch_pedestrian_graph --from-raw /data/raw/overpass_brockport_pedestrian_DATE.json
docker compose exec backend python -m scripts.apply_manual              # merge manual CSV → locations_verified.json
docker compose exec backend python -m scripts.import_locations --prune  # upsert into the database; delete dropped records
```

## Dining menu imports

Export each location's spreadsheet tab as its own CSV. The CSV should have a
row containing supported meal columns (`Breakfast`, `Brunch`, `Lunch`,
`Dinner`, `Late Night`),
with the date in the first column of each data row. Menu cells can contain
station headings followed by hyphen-prefixed items, as in the spreadsheet.
The importer stores the heading as the offering's station.

Run the import from the repository root. Each CSV must be mapped to the exact
name or UUID of its existing `locations` record. The current example exports
for Brockway, Harrison, The Square, and TRAX can be imported with:

```bash
docker compose exec backend python -m scripts.import_menus --file "Harrison Dining Hall=/data/manual/brockport menus - Harrison Dining Hall.csv" --file "Brockway Hall (Brockway Dining Hall)=/data/manual/brockport menus - Brockport Dining Hall.csv" --file "The Square=/data/manual/brockport menus - The Square at the Union.csv" --file "TRAX=/data/manual/brockport menus - TRAX.csv"
```

The importer reuses menu catalog items across dates and locations when
their names differ only by capitalization or whitespace. It keeps station
offerings and spreadsheet order separate, so the same item can appear at
different stations during one service. Imports are additive and safe to rerun:
existing items and offerings are not duplicated, and the importer does not
delete entries that are absent from a later CSV. Menu-item names are kept as
supplied; typos, abbreviations, and suffixes such as `DH` or `V` are not
guessed or merged.
Nutrition, allergen, and dietary values are not inferred from those suffixes.

The calendar reads menu locations from `GET /api/v1/menus/locations` and
date-bounded menus from
`GET /api/v1/menus/{location_id}?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`.
Locations returned by this read endpoint have available menu data. The map
shows a **Menu** action in a location's popup only when that location appears
in this list.

### Editing menus in the app

The **Menu calendar** dialog has an **Edit menus** mode. It can select any
active location, not only locations that already have a menu, and add or edit
meals for a selected service date. Each meal has a name and optional start/end
times. Offerings assign catalog items to a station and can include a price.
Editors can remove an offering, meal, or the entire menu for that date.

The food-item catalog can be searched while adding an offering. Catalog
entries are reusable across dates and locations. Editors can create or update
an item's name, category, description, calories, serving size/unit, protein,
carbohydrates, fat, fiber, sugar, sodium, vegetarian/vegan/gluten-free flags,
ingredients with optional quantities/units, and allergens with their status.
Menu prices are associated with the offering and service date.

Menu editing is currently public and does not require authentication. Any
user who can reach the application can create or change menu data. Do not
deploy this editor as a trusted or restricted workflow until an access-control
policy is added.

The menu API used by the editor is:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/menus/editor/locations` | List all active locations available for editing |
| `GET` | `/api/v1/menus/items` | List active food catalog items and their editable details |
| `POST` | `/api/v1/menus/items` | Create a food catalog item |
| `PUT` | `/api/v1/menus/items/{item_id}` | Replace a catalog item's editable details |
| `PUT` | `/api/v1/menus/{location_id}/{service_date}` | Replace all meals and offerings for that location and date |

The date-level `PUT` is a full replacement: submit the complete set of meals
and offerings that should remain. An empty `meals` list removes the entire
menu for that date. Catalog item edits affect every offering that reuses that
item. The date-bounded calendar response includes meal times and, for each
offering, its item ID, offering ID, station, display order, and applicable
price.

The public Overpass server is often at capacity (HTTP 502/504). The script retries with
exponential backoff; use `--endpoint` to point at another Overpass instance.
The pedestrian fetch uses the same retry, snapshot, and reprocessing behavior
as `fetch_osm`.
