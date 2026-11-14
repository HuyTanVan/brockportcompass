"""Import processed destination records into the database (idempotent upsert on source_ref).

    python -m scripts.import_locations                   # data/processed/locations.json
    python -m scripts.import_locations path/to/file.json
"""

import argparse
import json
import os
from pathlib import Path

from app.database.session import SessionLocal
from app.services.locations.importer import import_records

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", type=Path, default=DATA_DIR / "processed" / "locations.json")
    args = parser.parse_args()

    records = json.loads(args.path.read_text(encoding="utf-8"))
    with SessionLocal() as db:
        count = import_records(db, records)
    print(f"Imported {count} records from {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
