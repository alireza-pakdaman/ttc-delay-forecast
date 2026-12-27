"""The replay: it must not see the future, and it must compare fairly."""

import numpy as np
import pandas as pd
from made_up import END, made_up, weather

from ttc import evaluate, model
from ttc.model import CONDITIONS, History


def test_the_replay_cannot_see_the_future(monkeypatch):
    monkeypatch.setattr(evaluate, "MONTHS", 2)
    monkeypatch.setattr(evaluate, "FACTOR_MONTHS", 3)
    history, _ = made_up()
    table = weather(history.days[0], END, temperature=-5.0)
    table.loc[table["time"].dt.day % 5 == 0, "precipitation"] = 1.0  # so that snow has an effect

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
    both = np.ones((2, 2), dtype=bool)
    assert evaluate._at_random(happened, both, top=1).tolist() == [0, 0.5]


def test_the_report_on_two_days():
    days = pd.date_range("2026-01-05", "2026-01-06")
    history = History(["bus-52", "bus-9"], days, np.zeros((2, 2, 24), dtype=bool))
    happened = np.zeros((2, 2, 24), dtype=bool)
    happened[0, 1, :12] = True
    part = {
        "happened": happened,
        "forecast": np.stack([np.full((2, 24), 0.25), np.full((2, 24), 0.125)]),
        "average": np.full((2, 2, 24), 0.1),
    }
    snowy = weather("2026-01-01", "2026-01-06", temperature=-20.0)
    snowy.loc[snowy["time"] == "2026-01-06 02:00", "precipitation"] = 5.0
    trips = pd.DataFrame({"route_id": history.routes, "kind": 0, "hour": 16, "trips": 4.0})
    found = evaluate.report(history, {"bus": part}, snowy, trips)
    bus = found["modes"]["bus"]
    assert (found["from"], found["to"]) == ("2026-01-05", "2026-01-06")
    assert [(c["said"], c["happened"], c["hours"]) for c in bus["calibration"]] == [
        (0.125, 0.0, 48),
        (0.25, 0.25, 48),
    ]
    assert bus["worst"] == {
        "date": "2026-01-06",
        "snow": 10.7,
        "happened": 12.0,
        "forecast": 9.0,
        "average": 4.8,
    }
    assert bus["weather"]["snow"]["hours"] == 24


def test_picking_at_random_leaves_out_the_night_buses():
    trips = pd.DataFrame(
        {"route_id": ["bus-52", "bus-300"], "kind": 0, "hour": [16, 26 - 1], "trips": 4.0}
    )
    running = evaluate._running_in_rush(trips, np.array(["bus-300", "bus-52", "bus-9"]))
    assert running[:, 0].tolist() == [False, True, False]
    assert not running[:, 1:].any()  # only on weekdays


def test_snow_counts_on_the_day_it_falls():
    table = weather("2026-01-01", "2026-01-10", temperature=-20.0)
    table.loc[table["time"] == "2026-01-06 01:00", "precipitation"] = 5.0  # still the 5th
    days = pd.date_range("2026-01-05", "2026-01-07")
    assert evaluate._snow_per_day(table, days).round(1).tolist() == [10.7, 0, 0]


def test_hours_are_grouped_by_their_weather():
    seen = np.zeros((1, 24, len(CONDITIONS)))
    seen[0, :6, list(CONDITIONS).index("snow")] = 5
    happened = np.ones((2, 1, 24), dtype=bool)
    known = np.array([True, False])[:, None, None] & happened  # the second is too new
    part = {"happened": happened, "forecast": happened * 0.2, "average": happened * 0.1}
    found = evaluate._by_weather(part, known, seen)
    assert found["snow"] == {"hours": 6, "happened": 6, "forecast": 1.2, "average": 0.6}
    assert found["other"]["hours"] == 18
    assert found["cold"]["hours"] == 0
