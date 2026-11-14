"""Fetch food/library destinations around SUNY Brockport from OpenStreetMap (Overpass API).

Writes the untouched export to data/raw/ and processed records to data/processed/locations.json.

    python -m scripts.fetch_osm                      # fetch + process
    python -m scripts.fetch_osm --from-raw FILE      # re-process an existing raw export
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from app.services.locations.osm import OVERPASS_QUERY_TEMPLATE, process_overpass

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
USER_AGENT = "BrockportAI-student-project/0.1 (SUNY Brockport CSC 434)"
# Approximate SUNY Brockport campus center (search origin only).
CAMPUS_LAT, CAMPUS_LNG = 43.2097, -77.9519


def fetch(endpoint: str, query: str, attempts: int) -> dict:
    body = urllib.parse.urlencode({"data": query}).encode()
    delay = 15
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(endpoint, data=body, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"Attempt {attempt}/{attempts} failed: {exc}", file=sys.stderr)
            if attempt == attempts:
                raise
            print(f"Retrying in {delay}s…", file=sys.stderr)
            time.sleep(delay)
            delay *= 2
    raise AssertionError("unreachable")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from-raw", type=Path, help="Process an existing raw export instead of fetching")
    parser.add_argument("--radius", type=int, default=2000, help="Search radius in meters (default 2000)")
    parser.add_argument("--endpoint", default=os.environ.get("OVERPASS_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--attempts", type=int, default=4)
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    if args.from_raw:
        export = json.loads(args.from_raw.read_text(encoding="utf-8"))
        collected_at = export.get("_collected_at") or datetime.fromtimestamp(
            args.from_raw.stat().st_mtime, timezone.utc
        ).isoformat()
    else:
        query = OVERPASS_QUERY_TEMPLATE.format(radius=args.radius, lat=CAMPUS_LAT, lng=CAMPUS_LNG)
        export = fetch(args.endpoint, query, args.attempts)
        collected_at = now.isoformat()
        export["_collected_at"] = collected_at
        export["_query"] = query
        export["_endpoint"] = args.endpoint
        raw_path = DATA_DIR / "raw" / f"overpass_brockport_{now:%Y-%m-%d}.json"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(json.dumps(export, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Raw export: {raw_path}")

    records, skipped = process_overpass(export, collected_at=collected_at)
    out_path = DATA_DIR / "processed" / "locations.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

    by_category: dict[str, int] = {}
    for r in records:
        by_category[r["category"]] = by_category.get(r["category"], 0) + 1
    print(f"Processed {len(records)} records {by_category}; skipped {skipped} unusable elements")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
