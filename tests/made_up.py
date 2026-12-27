"""A made-up history of delays and made-up weather, for the tests of the model and the replay."""

import numpy as np
import pandas as pd

from ttc.model import History

END = pd.Timestamp("2026-11-30")


def weather(start, end, temperature=5.0, precipitation=0.0):
    time = pd.date_range(
        start, pd.Timestamp(end) + pd.Timedelta(days=2), freq="h", inclusive="left"
    )
    return pd.DataFrame(
        {"time": time, "temperature": temperature, "precipitation": precipitation, "rain": 0.0}
    )


def made_up(days=1500, routes=30, factor=None, seed=1):
    """Routes with a known chance of a delay: higher for higher numbers and in the rush hour."""
    dates = pd.date_range(end=END, periods=days)
    chance = np.outer(np.linspace(0.02, 0.2, routes), np.where(np.isin(range(24), [14, 15]), 2, 1))
    rate = np.repeat(-np.log1p(-chance)[:, None], days, axis=1)
    if factor is not None:
        rate = rate * factor
    delayed = np.random.default_rng(seed).random(rate.shape) < 1 - np.exp(-rate)
    return History([f"bus-{i:02}" for i in range(routes)], dates, delayed), chance
