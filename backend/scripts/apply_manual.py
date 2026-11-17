"""Merge the hand-collected CSV onto the OSM records and write the file to import.

    python -m scripts.apply_manual                     # data/manual/campus_verification_filled.csv
    python -m scripts.apply_manual path/to/file.csv

Reads data/processed/locations.json (output of fetch_osm) and writes
data/processed/locations_verified.json, which import_locations uses by default when it exists.
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from app.services.locations.manual import ManualDataError, apply_manual

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv_path", nargs="?", type=Path, default=DATA_DIR / "manual" / "campus_verification_filled.csv")
    args = parser.parse_args()

    records = json.loads((DATA_DIR / "processed" / "locations.json").read_text(encoding="utf-8"))
    with args.csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    try:
        merged, report = apply_manual(records, rows)
    except ManualDataError as exc:
        print(f"Error in {args.csv_path.name}: {exc}", file=sys.stderr)
        return 1

    out_path = DATA_DIR / "processed" / "locations_verified.json"
    out_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} rows → {len(merged)} records ({len(report['verified'])} verified)")
    for key in ("dropped", "added"):
        for item in report[key]:
            print(f"  {key}: {item}")
    unverified = [r["name"] for r in merged if not r["verified_at"]]
    if unverified:
        print(f"  not verified ({len(unverified)}): {', '.join(unverified)}")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
