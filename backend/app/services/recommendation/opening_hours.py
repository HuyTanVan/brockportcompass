"""Minimal parser for OSM `opening_hours` strings, used only to answer "is it open at time T?".

Supported subset (anything else returns None = unknown, never a guess):
  - "24/7"
  - rules separated by ";", each "[days] times", "[days] off" or "[days] unknown"
    ("unknown" marks days whose hours nobody could confirm, so they aren't read as closed)
  - days: comma-separated "Mo" or ranges "Mo-Fr" (wrapping ranges like "Fr-Mo" allowed);
    a rule without days applies to every day
  - times: comma-separated "HH:MM-HH:MM"; an end at or before the start runs past midnight
Later rules replace earlier ones for the days they name (OSM semantics).
Not supported: public holidays (PH), months/dates, week numbers, sunrise/sunset, "+", comments.
"""

import re
from datetime import datetime

_DAYS = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
_TIME_RANGE = re.compile(r"^(\d{2}):(\d{2})-(\d{2}):(\d{2})$")
_DAY_ITEM = re.compile(r"^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?$")

# weekday index (0 = Monday) -> list of (start_minute, end_minute); end <= start means past midnight.
# None means the hours for that day are unknown.
Schedule = dict[int, list[tuple[int, int]] | None]


def _minutes(hours: str, minutes: str) -> int | None:
    h, m = int(hours), int(minutes)
    if m >= 60 or h > 24 or (h == 24 and m != 0):
        return None
    return h * 60 + m


def _parse_days(selector: str) -> list[int] | None:
    days: list[int] = []
    for item in selector.split(","):
        match = _DAY_ITEM.match(item.strip())
        if not match:
            return None
        start = _DAYS.index(match.group(1))
        end = _DAYS.index(match.group(2)) if match.group(2) else start
        day = start
        while True:
            days.append(day)
            if day == end:
                break
            day = (day + 1) % 7
    return days


def _parse_times(selector: str) -> list[tuple[int, int]] | None:
    ranges: list[tuple[int, int]] = []
    for item in selector.split(","):
        match = _TIME_RANGE.match(item.strip())
        if not match:
            return None
        start = _minutes(match.group(1), match.group(2))
        end = _minutes(match.group(3), match.group(4))
        if start is None or end is None or start == 1440:
            return None
        ranges.append((start, end))
    return ranges


def parse(raw: str) -> Schedule | None:
    """Returns a weekly schedule, or None if the string uses anything outside the supported subset."""
    text = raw.strip()
    if not text:
        return None
    if text == "24/7":
        return {day: [(0, 1440)] for day in range(7)}

    schedule: Schedule = {day: [] for day in range(7)}
    for rule in text.split(";"):
        rule = rule.strip()
        if not rule:
            continue
        parts = rule.split(None, 1)
        if _DAY_ITEM.match(parts[0].split(",")[0]):
            days = _parse_days(parts[0])
            rest = parts[1].strip() if len(parts) > 1 else ""
        else:
            days, rest = list(range(7)), rule
        if days is None or not rest:
            return None
        if rest == "unknown":
            for day in days:
                schedule[day] = None
            continue
        if rest in ("off", "closed"):
            times: list[tuple[int, int]] | None = []
        else:
            times = _parse_times(rest)
        if times is None:
            return None
        for day in days:
            schedule[day] = list(times)
    return schedule


def is_open(opening_hours: dict | None, at: datetime) -> bool | None:
    """True/False when the stored hours can be parsed, None (unknown) otherwise.

    `opening_hours` is the stored JSON, e.g. {"format": "osm", "raw": "Mo-Fr 08:00-17:00"}.
    `at` must already be in the destination's local time zone.
    """
    if not opening_hours or opening_hours.get("format") != "osm":
        return None
    schedule = parse(str(opening_hours.get("raw", "")))
    if schedule is None:
        return None

    today, minute = at.weekday(), at.hour * 60 + at.minute
    today_ranges, yesterday_ranges = schedule[today], schedule[(today - 1) % 7]
    for start, end in today_ranges or []:
        if end > start and start <= minute < end:
            return True
        if end <= start and minute >= start:  # opened today, closes after midnight
            return True
    for start, end in yesterday_ranges or []:
        if end <= start and minute < end:  # opened yesterday, still open after midnight
            return True
    if today_ranges is None:
        return None  # not open past midnight from yesterday, and today's hours are unknown
    return False
