"""How good is the forecast? Replay the last twelve months and compare it with a simple average.

Each month is forecast with what was known then: delay files that end two months earlier, and
the weather as it was forecast the day before. The simple average is the share of days with a
delay on the same route, at the same hour, on the same kind of day, over the year before.
"""

import numpy as np
import pandas as pd

from . import model
from .model import CONDITIONS, FACTOR_MONTHS, History
from .service_day import DAY_START, HOURS, KINDS, day_kind

MONTHS = 12
TOP = {"line": 1, "streetcar": 3, "bus": 10}  # how many routes to pick for a rush hour
RUSH = slice(15 - DAY_START, 19 - DAY_START)  # 3 PM to 7 PM
STEPS = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3]  # borders between groups of forecasts
BAD = {"snow": 5, "cold": 5, "heat": 3, "rain": 5}  # CONDITIONS from which an hour is bad

COMPARED = ("forecast", "average")


def learning_months(last: pd.Period) -> pd.PeriodIndex:
    """Every month needed to fit the effects, for the replay and for the forecast made today."""
    return pd.period_range(last - (MONTHS - 1) - 2 - (FACTOR_MONTHS - 1), last)


def simple_average(history: History, until: pd.Timestamp) -> np.ndarray:
    end = history.days.get_loc(until) + 1
    kind = day_kind(history.days[end - 365 : end])
    year = history.delayed[:, end - 365 : end]
    return np.stack([year[:, kind == k].mean(axis=1) for k in range(len(KINDS))], axis=1)


def replay(history: History, evidence: dict, weather: pd.DataFrame) -> dict:
    """Forecast every hour of the last twelve months again, with what was known at the time.

    evidence: what model.evidence found, per month. weather: as forecast the day before.
    Returns, per mode and as routes x days x 24, what happened, the forecast and the average,
    leaving out routes that were too new for a forecast.
    """
    parts = []
    for month in pd.period_range(end=history.days[-1].to_period("M"), periods=MONTHS, freq="M"):
        until = model.known_by(month)
        learned = pd.period_range(end=month - 2, periods=FACTOR_MONTHS, freq="M")
        effects = model.fit_effects([evidence[m] for m in learned])
        normal, enough = model.normal(history, until)
        average = simple_average(history, until)
        average[~enough] = np.nan
        normal[~enough] = np.nan

        days = history.days[history.days.to_period("M") == month]
        at, kind = history.days.get_indexer(days), day_kind(days)
        seen = model.conditions(weather, days)
        part = {}
        for mode, of_mode in effects.items():
            rows = history.modes == mode
            part[mode] = {
                "happened": history.delayed[np.ix_(rows, at)],
                "forecast": model.forecast(normal[rows], of_mode, seen, kind),
                "average": average[rows][:, kind],
            }
        parts.append(part)
    return {
        mode: {
            name: np.concatenate([part[mode][name] for part in parts], axis=1)
            for name in ("happened", *COMPARED)
        }
        for mode in parts[0]
    }


def _picks(chance: np.ndarray, happened: np.ndarray, top: int) -> np.ndarray:
    """Of the `top` routes ranked highest for each afternoon rush, how many had a delay in it."""
    rush = 1 - np.prod(1 - chance[:, :, RUSH], axis=2)
    best = np.argsort(-np.nan_to_num(rush, nan=-1), axis=0, kind="stable")[:top]
    return np.take_along_axis(happened[:, :, RUSH].any(axis=2), best, axis=0).sum(axis=0)


def _at_random(happened: np.ndarray, running: np.ndarray, top: int) -> np.ndarray:
    """The same for routes picked at random from those that are running in the rush."""
    return top * (happened[:, :, RUSH].any(axis=2) & running).sum(axis=0) / running.sum(axis=0)


def _running_in_rush(trips: pd.DataFrame, routes: np.ndarray) -> np.ndarray:
    """Which routes have a trip in the afternoon rush, as routes x kinds of day.

    trips: Schedule.trips. The night buses would make picking at random look worse than it is.
    """
    rush = trips[trips["hour"].isin(HOURS[RUSH])]
    found = rush.pivot_table("trips", "route_id", "kind", aggfunc="sum")
    return (found.reindex(index=routes, columns=range(len(KINDS))) > 0).to_numpy()


def _by_weather(part: dict, known: np.ndarray, seen: np.ndarray) -> dict:
    """Hours with a delay, added up over all routes, in the hours of each kind of bad weather."""
    amount = {name: seen[:, :, i] for i, name in enumerate(CONDITIONS)}
    hours = {name: amount[name] >= least for name, least in BAD.items()}
    hours["other"] = ~np.any(list(hours.values()), axis=0)
    return {
        name: {"hours": int(chosen.sum())}
        | {
            key: round(float(np.where(known, part[key], 0)[:, chosen].sum()), 1)
            for key in ("happened", *COMPARED)
        }
        for name, chosen in hours.items()
    }


def _snow_per_day(weather: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    """cm of new snow in each service day."""
    snow = model.snowfall(weather.set_index("time"))
    day = (snow.index - pd.Timedelta(hours=DAY_START)).normalize()
    return snow.groupby(day).sum().reindex(days, fill_value=0).to_numpy()


def _worst_day(part: dict, known: np.ndarray, days: pd.DatetimeIndex, snow: np.ndarray) -> dict:
    """The day with the most hours with a delay, added up over all routes, and what was expected."""
    daily = {
        name: np.where(known, part[name], 0).sum(axis=(0, 2)) for name in ("happened", *COMPARED)
    }
    worst = int(daily["happened"].argmax())
    return {"date": str(days[worst].date()), "snow": round(float(snow[worst]), 1)} | {
        name: round(float(hours[worst]), 1) for name, hours in daily.items()
    }


def report(history: History, replayed: dict, weather: pd.DataFrame, trips: pd.DataFrame) -> dict:
    """The numbers on the accuracy page and in the README. weather: as it turned out."""
    days = history.days[-next(iter(replayed.values()))["happened"].shape[1] :]
    seen, snow = model.conditions(weather, days), _snow_per_day(weather, days)
    routes = np.array(history.routes)

    modes = {}
    for mode, part in replayed.items():
        happened, top = part["happened"], TOP[mode]
        known = ~np.isnan(part["forecast"])
        in_rush = _running_in_rush(trips, routes[history.modes == mode])[:, day_kind(days)]
        random = _at_random(happened, in_rush & known[:, :, 0], top)
        picks = {name: _picks(part[name], happened, top) for name in COMPARED} | {"random": random}
        said, true = part["forecast"][known], happened[known]
        group = np.digitize(said, STEPS)
        modes[mode] = {
            "top": top,
            "picks": {name: round(float(right.mean()), 2) for name, right in picks.items()},
            "calibration": [
                {
                    "said": round(float(said[group == g].mean()), 4),
                    "happened": round(float(true[group == g].mean()), 4),
                    "hours": int((group == g).sum()),
                }
                for g in np.unique(group)
            ],
            "weather": _by_weather(part, known, seen),
            "worst": _worst_day(part, known, days, snow),
        }
    return {"from": str(days[0].date()), "to": str(days[-1].date()), "modes": modes}
