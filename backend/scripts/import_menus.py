"""Import one or more dining-hall menu CSVs into the PostgreSQL database.

    python -m scripts.import_menus --file "Dining Hall Name=/data/menus/dining-hall.csv"
"""

import argparse
import csv
import sys
from pathlib import Path

from app.database.session import SessionLocal
from app.services.menus.importer import find_location, import_offerings, parse_menu_csv


def _file_argument(value: str) -> tuple[str, Path]:
    location, separator, path = value.partition("=")
    if not separator or not location.strip() or not path.strip():
        raise ValueError(f"Expected LOCATION=CSV_PATH, got {value!r}")
    return location.strip(), Path(path.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--file",
        action="append",
        required=True,
        metavar="LOCATION=CSV_PATH",
        help="CSV file and matching existing location name or UUID; repeat for more halls",
    )
    args = parser.parse_args()

    try:
        imports = []
        for value in args.file:
            location_name, path = _file_argument(value)
            imports.append((location_name, path, parse_menu_csv(path)))
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"Menu import error: {exc}", file=sys.stderr)
        return 1

    results = []
    try:
        with SessionLocal.begin() as db:
            for location_identifier, path, offerings in imports:
                location = find_location(db, location_identifier)
                summary = import_offerings(db, location.id, offerings)
                results.append((location.name, path, summary))
    except ValueError as exc:
        print(f"Menu import error: {exc}", file=sys.stderr)
        return 1

    for location_name, path, summary in results:
        print(
            f"{path}: {location_name} — added {summary.new_items} catalog items, "
            f"{summary.new_services} services and {summary.new_offerings} offerings; "
            f"updated {summary.updated_offerings} offering display orders"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
