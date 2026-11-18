"""Opening-hours parser. Hours strings below are test inputs, not real destination data."""

from datetime import datetime

import pytest

from app.services.recommendation.opening_hours import is_open, parse

# 2026-11-16 is a Monday.
MON_NOON = datetime(2026, 11, 16, 12, 0)
MON_0300 = datetime(2026, 11, 16, 3, 0)
SAT_NOON = datetime(2026, 11, 21, 12, 0)
SUN_0100 = datetime(2026, 11, 22, 1, 0)


def osm(raw: str) -> dict:
    return {"format": "osm", "raw": raw}


@pytest.mark.parametrize(
    ("raw", "at", "expected"),
    [
        ("24/7", MON_0300, True),
        ("04:30-21:00", MON_NOON, True),  # no day selector = every day
        ("04:30-21:00", MON_0300, False),
        ("Mo-Su 07:00-16:00", SAT_NOON, True),
        ("Mo-Fr 08:00-17:00", SAT_NOON, False),
        ("Mo-Fr 08:00-11:00,13:00-17:00", MON_NOON, False),  # lunch break
        ("Mo-Su 08:00-17:00; Sa off", SAT_NOON, False),  # later rule overrides
        ("Sa,Su 10:00-14:00", SAT_NOON, True),
        ("Fr-Mo 10:00-14:00", MON_NOON, True),  # wrapping day range
        ("Sa 18:00-02:00", SUN_0100, True),  # past midnight, from the previous day
        ("Mo-Su 11:00-24:00", MON_NOON, True),
    ],
)
def test_is_open(raw: str, at: datetime, expected: bool) -> None:
    assert is_open(osm(raw), at) is expected


@pytest.mark.parametrize(
    "raw",
    ["", "Mo-Fr 08:00-17:00; PH off", "sunrise-sunset", "Jan-Mar Mo 10:00-12:00", "Mo 25:00-26:00", "Mo-Fr"],
)
def test_unsupported_or_invalid_is_unknown(raw: str) -> None:
    assert parse(raw) is None
    assert is_open(osm(raw), MON_NOON) is None


def test_missing_or_other_format_is_unknown() -> None:
    assert is_open(None, MON_NOON) is None
    assert is_open({"format": "text", "raw": "9-5"}, MON_NOON) is None


def test_unknown_days_are_not_read_as_closed() -> None:
    hours = osm("Mo-Th 10:00-22:00; Fr-Su unknown")
    assert is_open(hours, MON_NOON) is True
    assert is_open(hours, SAT_NOON) is None  # unknown, not closed
    # Still answers from yesterday's overnight hours even when today is unknown.
    overnight = osm("Fr 20:00-02:00; Sa unknown")
    assert is_open(overnight, datetime(2026, 11, 21, 1, 0)) is True
    assert is_open(overnight, datetime(2026, 11, 21, 3, 0)) is None
