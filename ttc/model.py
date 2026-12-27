"""The forecast: what is normal for a route at this hour, times what the day changes.

normal   How often the route has had a delay at this hour on this kind of day. Recent days
         count more, and thin numbers are pulled towards what is usual for the route.
factor   One number an hour for all buses, all streetcars or all lines: how much snow, cold,
         heat, rain or a holiday changes the number of delays. 1 is an ordinary day.

chance = 1 - (1 - normal) ^ factor

The power comes from working with rates. A chance of 0.2 is a rate of -log(1 - 0.2) = 0.22
delays an hour. Rates can be multiplied and added up over hours, which chances cannot.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

from .service_day import DAY_START, HOURS, KINDS, day_kind, holiday_names

DELAY = 5  # a delay counts from this many minutes
FORECAST_DAYS = 7

# The half-lives, PULL_SHAPE and FACTOR_PULL were compared on December 2024 to November 2025, the
# twelve months before the replay. The others are first guesses. Half or double of any of them
# changes the top ten in the replay by less than 0.05.
MEMORY = 730  # days of history behind the normal rates
HALF_LIFE_SHAPE = 365  # days: how a route's delays spread over the day changes slowly
HALF_LIFE_LEVEL = 60  # days: how many it has changes faster
PULL_SHAPE = 250  # weight of the usual pattern, in days of evidence
PULL_LEVEL = 20
ENOUGH = 90  # days since the first delay before a route gets a forecast

# What changes a day, and the amount that makes a bad one.
CONDITIONS = {
    "holiday": 1,  # yes or no
    "snow": 10,  # cm in the last 24 hours
    "lying_snow": 10,  # cm from before that, fading by half every three days
    "cold": 10,  # degrees below -10 C
    "heat": 5,  # degrees above 30 C
    "rain": 10,  # mm in the last three hours
}
FACTOR_MONTHS = 36
FACTOR_PULL = 200  # keeps the effect of a condition seen on few days close to nothing


@dataclass
class History:
    """Which route had a delay in which hour of which service day."""

    routes: list[str]
    days: pd.DatetimeIndex
    delayed: np.ndarray  # routes x days x 24, True if at least one delay was reported

    @classmethod
    def of(cls, delays: pd.DataFrame, end: pd.Timestamp) -> "History":
        """delays: route_id, service_date and hour of every delay that counts."""
        delays = delays[delays["service_date"] <= end]
        days = pd.date_range(delays["service_date"].min(), end)
        routes = sorted(delays["route_id"].unique())
        delayed = np.zeros((len(routes), len(days), len(HOURS)), dtype=bool)
        route = pd.Index(routes).get_indexer(delays["route_id"])
        day = days.get_indexer(delays["service_date"])
        delayed[route, day, delays["hour"] - DAY_START] = True
        return cls(routes, days, delayed)

    @property
    def modes(self) -> np.ndarray:
        return np.array([route.split("-")[0] for route in self.routes])


def known_by(month: pd.Period) -> pd.Timestamp:
    """The last day in the files when a forecast for this month is made.

    The city publishes a month some weeks after it ends, so on the first days of March the
    newest rows are from January.
    """
    return (month - 2).to_timestamp(how="end").normalize()


def _pull(hits, days, usual, strength):
    """An average of what was seen and what is usual, weighted by the days of evidence."""
    return (hits + strength * usual) / (days + strength)


def normal(history: History, until: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
    """The normal chance per route, kind of day and hour, using nothing after `until`.

    Also returns which routes have enough history for a forecast.
    """
    end = history.days.get_loc(until) + 1
    start = max(0, end - MEMORY)
    delayed = history.delayed[:, start:end]
    kind = day_kind(history.days[start:end])
    age = np.arange(end - start)[::-1]

    seen = history.delayed[:, :end].any(axis=2)
    first = np.where(seen.any(axis=1), seen.argmax(axis=1), end)
    counted = np.arange(start, end) >= first[:, None]  # a new route has no days before its first
    for mode in np.unique(history.modes):
        # A day without a single delay on a whole mode is a hole in the files, not a perfect day.
        rows = history.modes == mode
        counted[rows] &= seen[rows, start:end].any(axis=0)
    slow = counted * 0.5 ** (age / HALF_LIFE_SHAPE)
    fast = counted * 0.5 ** (age / HALF_LIFE_LEVEL)

    # The level: how many hours a day have a delay, over the long run and lately.
    per_day = delayed.sum(axis=2)
    long_run = (per_day * slow).sum(axis=1) / np.maximum(slow.sum(axis=1), 1e-9)
    lately = _pull((per_day * fast).sum(axis=1), fast.sum(axis=1), long_run, PULL_LEVEL)

    # The shape: hits and days of evidence for every route, kind of day and hour.
    of_kind = np.stack([kind == k for k in range(len(KINDS))]).astype(float)
    hits = np.einsum("rdh,rd,kd->rkh", delayed, slow, of_kind)
    days = np.einsum("rd,kd->rk", slow, of_kind)[:, :, None]

    chance = np.zeros_like(hits)
    for mode in np.unique(history.modes):
        rows = history.modes == mode
        # The pattern of all routes of this mode together, scaled to the level of each route.
        level = long_run[rows][:, None, None]
        pattern = hits[rows].sum(axis=0) / np.maximum((days[rows] * level).sum(axis=0), 1e-9)
        chance[rows] = _pull(hits[rows], days[rows], level * pattern, PULL_SHAPE)

    chance *= (lately / np.maximum(long_run, 1e-9))[:, None, None]
    return chance.clip(0, 0.95), (end - first >= ENOUGH) & (long_run > 0)


def rate(chance: np.ndarray) -> np.ndarray:
    return -np.log1p(-chance)


def snowfall(weather: pd.DataFrame) -> pd.Series:
    """cm of new snow an hour, from the precipitation and the temperature.

    Cold snow is fluffier: 1 mm of water makes 5 mm of snow near zero and 22 mm at -20 C.
    """
    temperature = weather["temperature"]
    depth = (5 + 0.8 * (0.5 - temperature)).clip(5, 22) / 10
    return (weather["precipitation"] * depth).where(temperature <= 0.5, 0)


def conditions(weather: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    """The CONDITIONS in every hour of the given service days: days x 24 x conditions."""
    hourly = weather.set_index("time").sort_index()
    snow = snowfall(hourly)
    kept = 0.5 ** (1 / 72)  # the part of lying snow left after an hour
    before = snow.shift(24, fill_value=0).ewm(alpha=1 - kept, adjust=False).mean() / (1 - kept)
    table = pd.DataFrame(
        {
            "snow": snow.rolling(24, min_periods=1).sum().clip(upper=25),
            "lying_snow": before.clip(upper=40),
            "cold": (-10 - hourly["temperature"]).clip(0, 15),
            "heat": (hourly["temperature"] - 30).clip(0, 8),
            "rain": hourly["rain"].rolling(3, min_periods=1).sum().clip(upper=15),
        }
    )
    hours = days.repeat(len(HOURS)) + pd.to_timedelta(np.tile(HOURS, len(days)), unit="h")
    table = table.reindex(hours).fillna(0)
    table["holiday"] = np.repeat([name is not None for name in holiday_names(days)], len(HOURS))
    seen = table[list(CONDITIONS)].to_numpy(dtype=float)
    return seen.reshape(len(days), len(HOURS), len(CONDITIONS))


def evidence(history: History, weather: pd.DataFrame, month: pd.Period) -> dict:
    """One month to learn from: per mode and hour, the conditions, how many routes had a delay
    and how many the normal rates expected. The rates are those known two months earlier.

    Two delays on one route in the same hour count once, so the effects come out a little small,
    most of all for the busy lines.
    """
    days = history.days[history.days.to_period("M") == month]
    at = history.days.get_indexer(days)
    chance, enough = normal(history, known_by(month))
    seen = conditions(weather, days).reshape(-1, len(CONDITIONS))
    found = {}
    for mode in np.unique(history.modes):
        rows = (history.modes == mode) & enough
        delayed = history.delayed[np.ix_(rows, at)].sum(axis=0).ravel()
        expected = rate(chance[rows])[:, day_kind(days)].sum(axis=0).ravel()
        found[mode] = (seen, delayed, expected)
    return found


def fit_effects(months: list[dict]) -> dict[str, np.ndarray]:
    """What one unit of each condition does to the number of delays, per mode.

    The factor of an hour is exp(sum of effect x amount).
    """
    bad_day = np.array(list(CONDITIONS.values()))  # puts cm, degrees and mm on one scale
    effects = {}
    for mode in months[0]:
        parts = zip(*(month[mode] for month in months), strict=True)
        seen, delayed, expected = (np.concatenate(part) for part in parts)
        some = expected > 0
        seen, delayed, expected = seen[some] / bad_day, delayed[some], expected[some]
        # Poisson regression on delays per expected delay. Its intercept is not used: it is only
        # there so that a trend in the level, which the normal rate has, is not blamed on snow.
        regression = PoissonRegressor(alpha=FACTOR_PULL / expected.sum(), max_iter=500)
        regression.fit(seen, delayed / expected, sample_weight=expected)
        effects[mode] = regression.coef_ / bad_day
    return effects


def forecast(normal: np.ndarray, effects: np.ndarray, seen: np.ndarray, kind: np.ndarray):
    """The chance of a delay per route, day and hour. normal: routes x kinds of day x 24."""
    factor = np.exp(seen @ effects)
    return 1 - (1 - normal[:, kind]) ** factor
