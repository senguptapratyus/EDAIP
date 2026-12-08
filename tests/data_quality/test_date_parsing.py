"""The pandas-3 date fix: year-first dates never have day and month swapped."""

import pandas as pd

import edaip_dq
from app.core.config_store import SeedLookup
from edaip_dq.vendored.default_cleaning import _parse_dates

SETTINGS = edaip_dq.DQSettings.from_lookup(SeedLookup())


def test_year_first_dates_keep_month_and_day_even_when_column_is_day_first():
    values = pd.Series(["2024-06-30", "15/01/2024", "2024/02/01", "03.02.2024", "2024-03-05 14:30"])
    parsed = _parse_dates(values, dayfirst=True)
    assert [d.strftime("%Y-%m-%d %H:%M") for d in parsed] == [
        "2024-06-30 00:00",
        "2024-01-15 00:00",
        "2024-02-01 00:00",
        "2024-02-03 00:00",
        "2024-03-05 14:30",
    ]


def test_iso_dates_with_day_over_12_are_not_reported_invalid():
    df = pd.DataFrame(
        {"d": ["2024-06-30", "2024-07-31", "15/01/2024", "2024-08-25", "2024-09-28"]}, dtype=str
    )
    report = edaip_dq.assess(df, settings=SETTINGS)
    invalid = [v for v in report["violations_by_dimension"]["Validity"] if v["type"] == "Invalid Date"]
    assert invalid == []


def test_accepts_plain_lists():
    parsed = _parse_dates(["2024-06-08", "08/06/2024"], dayfirst=True)
    assert [d.strftime("%Y-%m-%d") for d in parsed] == ["2024-06-08", "2024-06-08"]
