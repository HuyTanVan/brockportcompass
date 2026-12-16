from datetime import date
from io import StringIO

import pytest

from app.services.menus.importer import normalize_name, parse_menu_csv_stream


def test_parse_multiline_cells_into_meal_station_and_items() -> None:
    source = StringIO(
        'November,Breakfast,Brunch,Lunch,Dinner\n'
        '11/1/26,"Breakfast\n- Bacon Slice\n- Hard Boiled Egg",,'
        '"Daily Feature\n- Grilled Chicken",\n'
    )

    offerings = parse_menu_csv_stream(source)

    assert [(item.service_date, item.meal_period, item.station, item.item_name) for item in offerings] == [
        (date(2026, 11, 1), "Breakfast", "Breakfast", "Bacon Slice"),
        (date(2026, 11, 1), "Breakfast", "Breakfast", "Hard Boiled Egg"),
        (date(2026, 11, 1), "Lunch", "Daily Feature", "Grilled Chicken"),
    ]


def test_parse_late_night_menu_column() -> None:
    source = StringIO('Date,Late Night\n11/29/26,"Daily Feature\n- Cauliflower Bites"\n')

    offerings = parse_menu_csv_stream(source)

    assert [(item.meal_period, item.station, item.item_name) for item in offerings] == [
        ("Late Night", "Daily Feature", "Cauliflower Bites")
    ]


def test_normalized_item_names_ignore_case_and_extra_whitespace() -> None:
    assert normalize_name("  Grilled   Chicken ") == normalize_name("grilled chicken")


def test_invalid_date_with_menu_data_is_reported() -> None:
    source = StringIO('Date,Breakfast\nnot-a-date,"Breakfast\n- Eggs"\n')

    with pytest.raises(ValueError, match="unsupported or invalid date"):
        parse_menu_csv_stream(source)
