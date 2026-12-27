"""The TTC's calendar. A service day runs from 2 AM to 2 AM, and a holiday runs like a Sunday."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import holidays
import numpy as np
import pandas as pd

TORONTO = ZoneInfo("America/Toronto")
DAY_START = 2
HOURS = range(DAY_START, DAY_START + 24)  # 24 and 25 are midnight and 1 AM of the next date

KINDS = ("weekday", "Saturday", "Sunday or holiday")
WEEKDAY, SATURDAY, SUNDAY = range(3)


def today(now: datetime | None = None) -> date:
    """The service day it is now: until 2 AM it is still yesterday."""
    now = now or datetime.now(TORONTO)
    return (now - timedelta(hours=DAY_START)).date()


def holiday_names(days: pd.DatetimeIndex) -> list[str | None]:
    years = range(days.min().year, days.max().year + 1)
    names = holidays.country_holidays("CA", subdiv="ON", years=years, observed=False)
    for year in years:  # not a public holiday by law, but the TTC runs its holiday service
        first = date(year, 8, 1)
        names[first + timedelta(days=-first.weekday() % 7)] = "Civic Holiday"
    return [names.get(day.date()) for day in days]


def day_kind(days: pd.DatetimeIndex) -> np.ndarray:
    holiday = np.array([name is not None for name in holiday_names(days)])
    sunday, saturday = days.day_of_week == 6, days.day_of_week == 5
    return np.select([holiday | sunday, saturday], [SUNDAY, SATURDAY], WEEKDAY)
