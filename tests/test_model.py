import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ttc import evaluate, model
from ttc.model import CONDITIONS, History
from ttc.service_day import SUNDAY, WEEKDAY

END = pd.Timestamp("2026-11-30")
SNOW = list(CONDITIONS).index("snow")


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


def test_normal_finds_the_real_chance():
    history, chance = made_up()
    found, enough = model.normal(history, END)
    assert enough.all()
    assert found[:, WEEKDAY] == pytest.approx(chance, abs=0.05)
    assert np.corrcoef(found[:, SUNDAY].ravel(), chance.ravel())[0, 1] > 0.95


def test_normal_uses_nothing_after_the_given_day():
    history, _ = made_up()
    until = END - pd.Timedelta(days=61)
    before = model.normal(history, until)
    history.delayed[:, -61:] = True
    after = model.normal(history, until)
    assert np.array_equal(before[0], after[0])
    assert np.array_equal(before[1], after[1])


def test_a_new_route_needs_90_days():
    history, _ = made_up()
    history.delayed[0, :-89] = False
    history.delayed[1, :-90] = False
    history.delayed[:2, [-89, -90], 0] = [[True, False], [True, True]]
    _, enough = model.normal(history, END)
    assert enough[:3].tolist() == [False, True, True]


def test_a_day_without_any_report_is_a_hole():
    history, _ = made_up()
    full, _ = model.normal(history, END)
    history.delayed[:, -400:-300] = False
    holed, _ = model.normal(history, END)
    assert holed.mean() == pytest.approx(full.mean(), rel=0.03)


def test_snow_is_fluffier_in_the_cold():
    table = pd.DataFrame({"temperature": [2, 0.5, -20, -30], "precipitation": [10.0] * 4})
    assert model.snowfall(table).round(1).tolist() == [0, 5.0, 21.4, 22.0]


def test_conditions_follow_the_service_day():
    table = weather("2026-01-01", "2026-01-10", temperature=-20.0)
    # 5 mm of water between midnight and 1 AM on the 6th: hour 24 of the service day of the 5th.
    table.loc[table["time"] == "2026-01-06 00:00", "precipitation"] = 5.0
    days = pd.date_range("2026-01-05", "2026-01-07")
    seen = model.conditions(table, days)
    assert seen.shape == (3, 24, len(CONDITIONS))
    snow, lying, cold = (
        seen[:, :, list(CONDITIONS).index(c)] for c in ("snow", "lying_snow", "cold")
    )
    assert snow[0, 21] == 0
    assert snow[0, 22] == pytest.approx(10.7)
    assert snow[1, 21] == pytest.approx(10.7)
    assert snow[1, 22] == 0  # 24 hours later it is lying snow, fading by half every three days
    assert lying[1, 22] == pytest.approx(10.7)
    assert lying[2, 22] == pytest.approx(10.7 * 0.5 ** (1 / 3))
    assert (cold == 10).all()


def test_effects_are_learned_from_the_delays():
    start = END - pd.DateOffset(months=30)
    table = weather(start, END, temperature=-5.0)
    snowy = table["time"].dt.day_of_year % 9 == 0
    table.loc[snowy, "precipitation"] = 1.0  # about 22 cm a day at -5 C
    days = pd.date_range(end=END, periods=1500)
    snow = model.conditions(table, days)[:, :, SNOW]
    history, _ = made_up(factor=np.exp(0.03 * snow))
    months = pd.period_range(end="2026-11", periods=18, freq="M")
    effects = model.fit_effects([model.evidence(history, table, m) for m in months])["bus"]
    assert effects[SNOW] == pytest.approx(0.03, abs=0.006)
    assert effects[SNOW + 1 :] == pytest.approx(0, abs=0.005)  # it was only the new snow


def test_the_example_shared_with_the_page():
    example = json.loads((Path(__file__).parent / "example.json").read_text())
    effects, amounts = (
        np.array([example[k][c] for c in CONDITIONS]) for k in ("effects", "amounts")
    )
    assert np.exp(effects @ amounts) == pytest.approx(example["factor"], abs=1e-4)
    usual = np.full((1, 3, 1), example["usual"])
    chance = model.forecast(usual, effects, amounts[None, None], np.array([WEEKDAY]))
    assert chance.item() == pytest.approx(example["chance"], abs=1e-4)


def test_the_replay_cannot_see_the_future(monkeypatch):
    monkeypatch.setattr(evaluate, "MONTHS", 2)
    monkeypatch.setattr(evaluate, "FACTOR_MONTHS", 3)
    history, _ = made_up()
    table = weather(history.days[0], END)

    def replayed():
        months = evaluate.learning_months(pd.Period("2026-11"))
        evidence = {month: model.evidence(history, table, month) for month in months}
        return evaluate.replay(history, evidence, table)["bus"]

    before = replayed()
    assert before["forecast"].shape == (30, 61, 24)
    history.delayed[:, -61:] = ~history.delayed[:, -61:]  # October and November turn out otherwise
    after = replayed()
    assert np.array_equal(before["forecast"], after["forecast"])
    assert np.array_equal(before["average"], after["average"])
    assert not np.array_equal(before["happened"], after["happened"])


def test_the_report_counts_what_was_picked_right():
    # Two routes, two days. The first is always ranked higher, and delayed on one of the days.
    chance = np.stack([np.full((2, 24), 0.3), np.full((2, 24), 0.1)])
    happened = np.zeros((2, 2, 24), dtype=bool)
    happened[0, 1, evaluate.RUSH.start] = True
    assert evaluate._picks(chance, happened, top=1).tolist() == [0, 1]
    assert evaluate._at_random(chance, happened, top=1).tolist() == [0, 0.5]
