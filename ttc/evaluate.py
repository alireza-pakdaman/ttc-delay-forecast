"""How good is the forecast? Replay the last twelve months and compare it with a simple average.

Each month is forecast with what was known then: delay files that end two months earlier, and
the weather as it was forecast the day before. The simple average is the share of days with a
delay on the same route, at the same hour, on the same kind of day, over the year before.
"""

import numpy as np
import pandas as pd

from . import model
from .model import CONDITIONS, FACTOR_MONTHS, History
from .service_day import DAY_START, KINDS, day_kind

MONTHS = 12
TOP = {"line": 1, "streetcar": 3, "bus": 10}  # how many routes to pick for a rush hour
RUSH = slice(15 - DAY_START, 19 - DAY_START)  # 3 PM to 7 PM
STEPS = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3]  # borders between groups of forecasts
SNOW_DAY = 5  # cm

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


def _at_random(chance: np.ndarray, happened: np.ndarray, top: int) -> np.ndarray:
    """The same for routes picked at random."""
    known = ~np.isnan(chance[:, :, 0])
    return top * (happened[:, :, RUSH].any(axis=2) & known).sum(axis=0) / known.sum(axis=0)


def _log_loss(chance: np.ndarray, happened: np.ndarray) -> float:
    chance = chance.clip(1e-5, 1 - 1e-5)
    return float(-np.log(np.where(happened, chance, 1 - chance)).mean())


def _interval(per_day: np.ndarray, draws: int = 2000) -> list[float]:
    """A 95 % interval for the mean over days, from drawing the days again and again."""
    picks = np.random.default_rng(0).integers(len(per_day), size=(draws, len(per_day)))
    return [round(float(q), 2) for q in np.quantile(per_day[picks].mean(axis=1), [0.025, 0.975])]


def report(history: History, replayed: dict, weather: pd.DataFrame) -> dict:
    """The numbers on the accuracy page and in the README. weather: as it turned out."""
    days = history.days[-next(iter(replayed.values()))["happened"].shape[1] :]
    seen = model.conditions(weather, days)
    snow = seen[:, :, list(CONDITIONS).index("snow")].max(axis=1)

    modes = {}
    for mode, part in replayed.items():
        happened, top = part["happened"], TOP[mode]
        known = ~np.isnan(part["forecast"])
        picks = {name: _picks(part[name], happened, top) for name in COMPARED}
        random = _at_random(part["forecast"], happened, top)
        said, true = part["forecast"][known], happened[known]
        group = np.digitize(said, STEPS)
        modes[mode] = {
            "routes": int(known.any(axis=(1, 2)).sum()),
            "top": top,
            "picks": {name: round(float(p.mean()), 2) for name, p in picks.items()}
            | {"random": round(float(random.mean()), 2)},
            "picks_gain": _interval(picks["forecast"] - picks["average"]),
            "log_loss": {name: round(_log_loss(part[name][known], true), 4) for name in COMPARED},
            "calibration": [
                {
                    "said": round(float(said[group == g].mean()), 4),
                    "happened": round(float(true[group == g].mean()), 4),
                    "hours": int((group == g).sum()),
                }
                for g in np.unique(group)
            ],
            # Hours with a delay, added up over all routes, for each day.
            "daily": {
                name: np.where(known, part[name], 0).sum(axis=(0, 2)).round(1).tolist()
                for name in ("happened", *COMPARED)
            },
        }
    return {
        "from": str(days[0].date()),
        "to": str(days[-1].date()),
        "snow": snow.round(1).tolist(),
        "snow_day": SNOW_DAY,
        "modes": modes,
    }
