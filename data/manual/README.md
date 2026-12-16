# Manually collected data

`campus_verification_filled.csv` has one row per record from the OpenStreetMap import
(filled in 2026-11-17). The left columns come from OSM; the right columns were filled in by hand. Leave a cell empty if you
don't know; empty means "unknown", never "no".

Opens in Excel or Google Sheets. Keep the `source_ref` column as it is; it links each row back to the database record.

## Columns to fill

| Column | What to write | Example |
| --- | --- | --- |
| `still_exists` | `yes`, `unverified` (couldn't confirm), `no` (closed or wrong; dropped), or `duplicate` (dropped) | `yes` |
| `correct_name` | Only if the OSM name is wrong or outdated | `Seymour Union` |
| `hours` | Hours in this format: days, then times; separate rules with `;`. Use `off` for closed days and `unknown` for days you couldn't confirm | `Mo-Fr 07:30-20:00; Sa 10:00-16:00; Su unknown` |
| `price_level` | Food only: `$` (under $10), `$$` ($10–25), `$$$` ($25–50), `$$$$` (over $50), or 1–4 | `$` |
| `typical_meal_usd` | Food only, optional: a typical meal price you saw. Used for budget checks instead of `price_level` | `9.50` |
| `cuisine` | Food only: lowercase, separated by `;` | `pizza;italian` |
| `wheelchair` | `yes`, `limited`, or `no` | `yes` |
| `accessibility_notes` | Accessible entrance, elevator, and so on | `ramp on north side` |
| `study_space` | `yes` (anyone; included in study-space answers), `residents` (residents only; not suggested), or `no` | `yes` |
| `study_notes` | Quiet or group, outlets, floor or room | `quiet floor 3, outlets` |
| `services_offered` | For campus buildings: offices or services inside, separated by `;` | `Registrar; Financial Aid` |
| `source` | **Required for anything you fill in:** a URL, or `visited` | `https://www.brockport.edu/...` |
| `date_checked` | When you checked it | `2026-11-20` |
| `notes` | Anything else | |

## Missing places

Add a new row at the bottom with `source_ref` left empty. Fill in `name`, `category`
(`food`, `library`, `service`, `recreation`, `campus_building`, `residence`) and, if you can,
`latitude`/`longitude` (right-click the spot in Google Maps to copy them).

Known gaps (in OSM but not under a tag the import uses, or not mapped at all):

- Tower Fine Arts Center, Vanderhoof Hall, Albert W. Brown Building, Student Townhomes
- Food and coffee spots inside Seymour College Union or other buildings (OSM maps only Brockway and Harrison dining halls)
- Study spaces other than Drake Memorial Library (lounges, labs, union seating)

## Applying changes

After editing the CSV:

```bash
docker compose exec backend python -m scripts.apply_manual              # validates and merges; errors name the line
docker compose exec backend python -m scripts.import_locations --prune
```

A row is **Verified** only with `still_exists = yes`, a `source` and a `date_checked`.

## Menu exports

The `brockport menus - *.csv` files are separate menu exports, not inputs to
`scripts.apply_manual`. They are imported into the menu tables with
`scripts.import_menus`; see [the data README](../README.md) for the expected
CSV layout, location mapping, and import command. The exports map to these
existing locations:

| Export | Location |
| --- | --- |
| `brockport menus - Brockport Dining Hall.csv` | `Brockway Hall (Brockway Dining Hall)` |
| `brockport menus - Harrison Dining Hall.csv` | `Harrison Dining Hall` |
| `brockport menus - The Square at the Union.csv` | `The Square` |
| `brockport menus - TRAX.csv` | `TRAX` |
