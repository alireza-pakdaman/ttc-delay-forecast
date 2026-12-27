"""The API and the web page.

Every address ends in .json and takes no parameters, so `export` can save each answer as a file
and a static host can stand in for this server.
"""

from datetime import timedelta
from pathlib import Path

import pandas as pd
from flask import Flask, abort, send_from_directory

from . import model
from .model import CONDITIONS, DELAY, FORECAST_DAYS
from .service_day import DAY_START, HOURS, day_kind, holiday_names, today
from .store import connect, query

WEB = Path(__file__).parent.parent / "web" / "dist"

app = Flask(__name__, static_folder=None)
app.json.sort_keys = False
app.json.compact = True

# The delays that count in the last twelve months of the files, of one route or of all.
YEAR = """
    year AS (
        SELECT d.* FROM delays d, state s
        WHERE d.minutes >= %(delay)s
          AND d.service_date > s.data_until - interval '1 year' AND d.service_date <= s.data_until
          AND (%(route)s::text IS NULL OR d.route_id = %(route)s)
    )
"""


@app.get("/api/routes.json")
def routes():
    """Every route and its line on the map, and the stations of the rapid transit lines."""
    with connect() as conn:
        found = query(
            conn, "SELECT id, mode, number, name, paths FROM routes ORDER BY length(number), number"
        )
        stations = query(
            conn,
            """
            SELECT route_id, json_agg(json_build_array(name, lon, lat) ORDER BY position) AS stops
            FROM stations GROUP BY route_id
            """,
        )
    return {"routes": found, "stations": {row["route_id"]: row["stops"] for row in stations}}


@app.get("/api/forecast.json")
def forecast():
    """The parts of the forecast for today and the next six days.

    The chance of a delay is 1 - (1 - usual) ^ factor, where factor is exp(sum of effect x
    amount) over the conditions. The page puts them together, so that it can also answer
    "what if it snows?" without asking the server. After a week without an update only the last
    day is left. The page then shows what is usual, and says so.
    """
    with connect() as conn:
        (state,) = query(conn, "SELECT updated, data_until, effects FROM state")
        weather = query(
            conn,
            """
            SELECT time, temperature, precipitation, rain FROM weather
            WHERE time > (SELECT max(time) FROM weather) - interval '45 days' ORDER BY time
            """,
        )
        found = query(
            conn,
            f"""
            WITH {YEAR},
            reasons AS (
                SELECT route_id, mode() WITHIN GROUP (ORDER BY cause) AS cause
                FROM year GROUP BY route_id
            )
            SELECT route_id, cause,
                   array_agg(round(chance::numeric, 4)::float ORDER BY kind, hour) AS usual,
                   array_agg(round(trips::numeric, 1)::float ORDER BY kind, hour) AS trips
            FROM usual LEFT JOIN reasons USING (route_id)
            GROUP BY route_id, cause ORDER BY route_id
            """,
            route=None,
            delay=DELAY,
        )

    weather = pd.DataFrame(weather, columns=["time", "temperature", "precipitation", "rain"])
    # Only days with weather for all 24 hours: the last one ends at 2 AM on the next date.
    last = (weather["time"].max() - timedelta(hours=HOURS[-1])).normalize()
    days = pd.date_range(min(pd.Timestamp(today()), last), last)[:FORECAST_DAYS]

    seen = model.conditions(weather, days).round(1)
    hours = days.repeat(len(HOURS)) + pd.to_timedelta(list(HOURS) * len(days), unit="h")
    air = weather.set_index("time")["temperature"].reindex(hours).round(1)
    return {
        "updated": state["updated"].isoformat(timespec="minutes"),
        "data_until": str(state["data_until"]),
        "days": [
            {"date": str(day.date()), "kind": int(kind), "holiday": holiday}
            for day, kind, holiday in zip(days, day_kind(days), holiday_names(days), strict=True)
        ],
        "temperature": _lists_of_24(air.to_list()),
        "conditions": {
            name: seen[:, :, i].tolist() for i, name in enumerate(CONDITIONS) if name != "holiday"
        },
        "effects": state["effects"],
        "routes": {
            row["route_id"]: {
                "usual": None if row["usual"][0] is None else _lists_of_24(row["usual"]),
                "trips": _lists_of_24(row["trips"]),
                "cause": row["cause"],
            }
            for row in found
        },
    }


def _lists_of_24(values: list) -> list[list]:
    return [values[start : start + 24] for start in range(0, len(values), 24)]


def _week(conn, asked: dict) -> list[list[int]]:
    """Delays by weekday (Monday first) and hour, as 7 lists of 24."""
    found = query(
        conn,
        f"""
        WITH {YEAR}
        SELECT extract(isodow FROM service_date)::int AS weekday, hour, count(*) AS delays
        FROM year GROUP BY 1, 2
        """,
        **asked,
    )
    week = [[0] * len(HOURS) for _ in range(7)]
    for row in found:
        week[row["weekday"] - 1][row["hour"] - DAY_START] = row["delays"]
    return week


@app.get("/api/routes/<route>.json")
def route(route: str):
    """The record of one route: when, why and where it was delayed in the last twelve months."""
    asked = {"route": route, "delay": DELAY}
    with connect() as conn:
        if not query(conn, "SELECT 1 FROM routes WHERE id = %(route)s", route=route):
            abort(404)
        causes = query(
            conn,
            f"""
            WITH {YEAR}
            SELECT cause, count(*) AS delays,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) AS typical
            FROM year WHERE cause IS NOT NULL
            GROUP BY cause ORDER BY delays DESC, cause
            """,
            **asked,
        )
        places = query(
            conn,
            f"""
            WITH {YEAR}
            SELECT place, count(*) AS delays FROM year WHERE place IS NOT NULL
            GROUP BY place ORDER BY delays DESC, place LIMIT 10
            """,
            **asked,
        )
        months = query(
            conn,
            """
            SELECT count(d.service_date) AS delays
            FROM state s
            CROSS JOIN generate_series('2014-01-01', s.data_until, interval '1 month') AS month
            LEFT JOIN delays d
                ON d.service_date >= month AND d.service_date < month + interval '1 month'
                AND d.minutes >= %(delay)s AND d.route_id = %(route)s
            GROUP BY month ORDER BY month
            """,
            **asked,
        )
        return {
            "week": _week(conn, asked),
            "causes": causes,
            "places": places,
            "months": [row["delays"] for row in months],
        }


@app.get("/api/history.json")
def history():
    """The whole network: delays per month since 2014, and the last twelve months in detail."""
    asked = {"route": None, "delay": DELAY}
    with connect() as conn:
        (reports,) = query(conn, "SELECT count(*) AS n FROM delays")
        months = query(
            conn,
            """
            WITH per_month AS (
                SELECT mode, date_trunc('month', service_date) AS month, count(*) AS delays
                FROM delays WHERE minutes >= %(delay)s GROUP BY 1, 2
            )
            SELECT mode, array_agg(coalesce(delays, 0) ORDER BY month) AS delays
            FROM state s
            CROSS JOIN generate_series('2014-01-01', s.data_until, interval '1 month') AS month
            CROSS JOIN (SELECT DISTINCT mode FROM delays) AS modes
            LEFT JOIN per_month USING (mode, month)
            GROUP BY mode
            """,
            **asked,
        )
        causes = query(
            conn,
            f"""
            WITH {YEAR}
            SELECT mode, cause, count(*) AS delays FROM year WHERE cause IS NOT NULL
            GROUP BY mode, cause ORDER BY delays DESC, cause
            """,
            **asked,
        )
        ranking = query(
            conn,
            f"""
            WITH {YEAR}
            SELECT routes.id, count(*) AS delays,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) AS typical,
                   mode() WITHIN GROUP (ORDER BY cause) AS cause
            FROM year JOIN routes ON routes.id = route_id
            GROUP BY routes.id ORDER BY delays DESC, routes.id
            """,
            **asked,
        )
        return {
            "reports": reports["n"],
            "months": {row["mode"]: row["delays"] for row in months},
            "week": _week(conn, asked),
            "causes": causes,
            "routes": ranking,
        }


@app.get("/api/accuracy.json")
def accuracy():
    """How the forecast did over the last twelve months."""
    with connect() as conn:
        (state,) = query(conn, "SELECT accuracy FROM state")
        return state["accuracy"]


@app.get("/")
@app.get("/<path:path>")
def page(path: str = "index.html"):
    return send_from_directory(WEB, path)


def export(folder: Path) -> None:
    """Save every answer of the API as a file with the same address."""
    client = app.test_client()
    with connect() as conn:
        ids = [row["id"] for row in query(conn, "SELECT id FROM routes ORDER BY id")]
    names = ["forecast", "routes", "history", "accuracy", *(f"routes/{id}" for id in ids)]
    for name in names:
        answer = client.get(f"/api/{name}.json")
        if answer.status_code != 200:
            raise SystemExit(f"/api/{name}.json answered {answer.status}")
        path = folder / "api" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(answer.data)
    print(f"{len(names)} files in {folder / 'api'}")
