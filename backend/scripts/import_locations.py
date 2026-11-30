"""Import processed destination records into the database (idempotent upsert on source_ref).

    python -m scripts.import_locations                   # locations_verified.json if present, else locations.json
    python -m scripts.import_locations path/to/file.json
    python -m scripts.import_locations --prune           # also delete DB rows that aren't in the file
"""

import argparse
import json
import os
from pathlib import Path

from app.database.session import SessionLocal
from app.services.locations.importer import import_records, prune_missing

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))


def main() -> int:
    # 1. Parse command line arguments
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", type=Path, default=None)
    parser.add_argument("--prune", action="store_true", help="Delete rows whose source_ref is not in the file")
    args = parser.parse_args()

    # 2. Determine which file to import
    path = args.path
    if path is None:
        verified = DATA_DIR / "processed" / "locations_verified.json"
        path = verified if verified.exists() else DATA_DIR / "processed" / "locations.json"

    records = json.loads(path.read_text(encoding="utf-8"))
    with SessionLocal() as db:
        count = import_records(db, records)
        print(f"Imported {count} records from {path}")
        if args.prune:
            removed = prune_missing(db, {r["source_ref"] for r in records})
            print(f"Pruned {len(removed)} records not in the file: {', '.join(removed) or '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
