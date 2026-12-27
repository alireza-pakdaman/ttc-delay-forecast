from datetime import date, datetime

import pandas as pd

from ttc.service_day import SATURDAY, SUNDAY, WEEKDAY, day_kind, holiday_names, today


def test_until_2_am_it_is_still_yesterday():
    assert today(datetime(2026, 12, 27, 1, 59)) == date(2026, 12, 26)
    assert today(datetime(2026, 12, 27, 2, 0)) == date(2026, 12, 27)


def test_holidays_run_like_sundays():
    days = pd.to_datetime(["2026-12-23", "2026-12-25", "2026-12-26", "2026-12-27", "2026-11-28"])
    assert day_kind(days).tolist() == [WEEKDAY, SUNDAY, SUNDAY, SUNDAY, SATURDAY]


def test_civic_holiday_is_the_first_monday_of_august():
    days = pd.to_datetime(["2025-08-04", "2026-08-03", "2027-08-02", "2026-08-10"])
    assert holiday_names(days) == ["Civic Holiday"] * 3 + [None]
