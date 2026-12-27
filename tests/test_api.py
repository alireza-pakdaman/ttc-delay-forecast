"""The API with a small made-up city in a real PostgreSQL database."""

import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import psycopg
import pytest
from psycopg.types.json import Jsonb

from ttc import store
from ttc.api import app, export
from ttc.model import CONDITIONS
from ttc.service_day import HOURS, today

DATA_UNTIL = pd.Timestamp("2026-11-30")


def tables():
    routes = [("line-1", "line", "1"), ("bus-52", "bus", "52"), ("bus-9", "bus", "9")]
    usual = pd.MultiIndex.from_product(
        [[route for route, *_ in routes], range(3), HOURS], names=["route_id", "kind", "hour"]
    ).to_frame(index=False)
    usual["trips"] = 4.0
    usual["chance"] = np.where(usual["route_id"] == "bus-9", np.nan, 0.1)  # 9 is a new route
    delay = {
        "mode": "bus",
        "route_id": "bus-52",
        "service_date": DATA_UNTIL,  # a Monday
        "hour": 17,
        "minutes": 10,
        "cause": "Cleaning",
        "place": "LAWRENCE STATION",
    }
    delays = pd.DataFrame(
        [
            delay,
            delay | {"minutes": 20},
            delay | {"minutes": 4},  # too short to count
            delay | {"service_date": DATA_UNTIL - pd.DateOffset(years=1)},  # a day too old
            delay | {"mode": "line", "route_id": "line-1", "hour": 25, "place": None},
            delay | {"route_id": None, "place": "ARROW GARAGE"},
        ]
    )
    start = pd.Timestamp(today()) - timedelta(days=40)
    time = pd.date_range(start, periods=48 * 24, freq="h")
    air = -12.0 - time.hour / 10  # another one each hour
    weather = pd.DataFrame({"time": time, "temperature": air, "precipitation": 0.1, "rain": 0.0})
    state = {
        "updated": datetime.now(UTC),
        "data_until": DATA_UNTIL.date(),
        "effects": Jsonb({"bus": dict.fromkeys(CONDITIONS, 0.01)}),
        "accuracy": Jsonb({"from": "2025-12-01"}),
    }
    return {
        "routes": pd.DataFrame(routes, columns=["id", "mode", "number"]).assign(
            name="Some Street", paths="[[[-79.4, 43.7], [-79.5, 43.8]]]"
        ),
        "stations": pd.DataFrame(
            [("line-1", 1, "Union", 43.6, -79.3), ("line-1", 0, "Finch", 43.7, -79.4)],
            columns=["route_id", "position", "name", "lat", "lon"],
        ),
        "usual": usual,
        "delays": delays,
        "weather": weather,
        "state": pd.DataFrame([state]),
    }


@pytest.fixture(scope="module")
def client():
    try:
        store.connect().close()
    except psycopg.OperationalError as error:
        pytest.skip(f"no test database: {error}")
    store.load(tables())
    return app.test_client()


def get(client, path):
    answer = client.get(path)
    assert answer.status_code == 200

    def refuse(value):
        raise AssertionError(f"{value} is not valid JSON")

    return json.loads(answer.data, parse_constant=refuse)


def test_forecast_has_the_parts_for_seven_days(client):
    found = get(client, "/api/forecast.json")
    assert [day["date"] for day in found["days"]] == [
        str(today() + timedelta(days=i)) for i in range(7)
    ]
    clock = [hour % 24 for hour in HOURS]  # 2 AM first
    assert found["temperature"] == [[round(-12 - hour / 10, 1) for hour in clock]] * 7
    assert found["conditions"]["cold"][0] == [round(2 + hour / 10, 1) for hour in clock]
    assert np.array(found["routes"]["bus-52"]["usual"]).shape == (3, 24)
    assert found["routes"]["bus-52"]["usual"][0][0] == 0.1
    assert found["routes"]["bus-52"]["cause"] == "Cleaning"
    assert found["routes"]["bus-9"]["usual"] is None
    assert found["routes"]["bus-9"]["cause"] is None
    assert found["routes"]["bus-9"]["trips"][2] == [4.0] * 24


def test_after_weeks_without_an_update_there_is_still_an_answer(client, monkeypatch):
    monkeypatch.setattr("ttc.api.today", lambda: today() + timedelta(days=60))
    found = get(client, "/api/forecast.json")
    assert [day["date"] for day in found["days"]] == [str(today() + timedelta(days=6))]
    assert found["routes"]["bus-52"]["usual"][0][0] == 0.1


def test_routes_come_with_paths_and_stations_in_order(client):
    found = get(client, "/api/routes.json")
    assert [route["number"] for route in found["routes"]] == ["1", "9", "52"]
    assert found["routes"][0]["paths"][0][0] == [-79.4, 43.7]
    assert [stop[0] for stop in found["stations"]["line-1"]] == ["Finch", "Union"]


def test_a_route_counts_delays_of_the_last_twelve_months(client):
    found = get(client, "/api/routes/bus-52.json")
    assert found["week"][0][17 - HOURS[0]] == 2
    assert sum(map(sum, found["week"])) == 2
    assert found["causes"] == [{"cause": "Cleaning", "delays": 2, "typical": 15.0}]
    assert found["places"] == [{"place": "LAWRENCE STATION", "delays": 2}]
    assert len(found["months"]) == 13 * 12 - 1  # January 2014 to November 2026
    assert found["months"][-1] == 2
    assert found["months"][-13] == 1


def test_an_unknown_route_is_not_found(client):
    assert client.get("/api/routes/bus-1000.json").status_code == 404


def test_history_covers_the_network(client):
    found = get(client, "/api/history.json")
    assert found["reports"] == 6
    assert [(route["id"], route["delays"]) for route in found["routes"]] == [
        ("bus-52", 2),
        ("line-1", 1),
    ]
    assert found["week"][0][25 - HOURS[0]] == 1
    assert {mode: sum(months) for mode, months in found["months"].items()} == {"bus": 4, "line": 1}


def test_export_writes_what_the_api_answers(client, tmp_path):
    export(tmp_path)
    assert (tmp_path / "api/routes/line-1.json").exists()
    assert (tmp_path / "api/history.json").read_bytes() == client.get("/api/history.json").data


def test_a_failed_load_keeps_the_old_data(client):
    broken = tables()
    broken["usual"].loc[0, "route_id"] = "bus-1000"  # no such route
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        store.load(broken)
    assert get(client, "/api/history.json")["reports"] == 6
