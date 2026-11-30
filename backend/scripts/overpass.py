"""Shared Overpass API settings and fetch helper for OSM acquisition scripts."""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
USER_AGENT = "BrockportAI-student-project/0.1 (SUNY Brockport CSC 434)"
CAMPUS_LAT, CAMPUS_LNG = 43.2097, -77.9519


def fetch(endpoint: str, query: str, attempts: int) -> dict:
    """Fetch an Overpass response with retries and exponential backoff."""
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
