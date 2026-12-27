"""Read the TTC schedule (GTFS): routes, their lines on the map, stations and trips per hour."""

import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .service_day import DAY_START, day_kind

LINES = {"1", "2", "4", "5", "6"}
MODES = {"0": "streetcar", "1": "line", "3": "bus"}
LINE_NAMES = {
    "1": "Yonge-University",
    "2": "Bloor-Danforth",
    "4": "Sheppard",
    "5": "Eglinton",
    "6": "Finch West",
}


class Schedule:
    def __init__(self, path: Path):
        with ZipFile(path) as archive:

            def table(name, columns, types=str):
                return pd.read_csv(archive.open(f"{name}.txt"), usecols=columns, dtype=types)

            routes = table(
                "routes", ["route_id", "route_short_name", "route_long_name", "route_type"]
            )
            trips = table(
                "trips", ["route_id", "service_id", "trip_id", "direction_id", "shape_id"]
            )
            stops = table("stops", ["stop_id", "stop_name", "stop_lat", "stop_lon"])
            shapes = table(
                "shapes",
                ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"],
                {"shape_id": str, "shape_pt_lat": float, "shape_pt_lon": float},
            )
            times = table(
                "stop_times",
                ["trip_id", "departure_time", "stop_id", "stop_sequence"],
                {"trip_id": str, "departure_time": str, "stop_id": str, "stop_sequence": int},
            )
            calendar = table("calendar", None)
            exceptions = table("calendar_dates", None)

        number = routes["route_short_name"]
        mode = routes["route_type"].map(MODES).mask(number.isin(LINES), "line")
        name = number.map(LINE_NAMES).fillna(routes["route_long_name"])
        routes = routes.assign(id=mode + "-" + number, mode=mode, number=number, name=name)
        trips = trips.merge(routes[["route_id", "id"]], on="route_id")

        self.paths = _paths(trips, shapes)
        found = routes["id"].isin(self.paths)  # a route can be listed without any trip
        self.routes = routes.loc[found, ["id", "mode", "number", "name"]]
        lines = self.routes.loc[self.routes["mode"] == "line", "id"]
        self.stations = _stations(trips, times, stops, lines)
        self.trips = _trips_per_hour(trips, times, _running(calendar, exceptions))


def _running(calendar: pd.DataFrame, exceptions: pd.DataFrame) -> pd.DataFrame:
    """Which services run on which date: the weekly pattern plus the listed exceptions."""
    dates = pd.date_range(calendar["start_date"].min(), calendar["end_date"].max())
    pairs = {
        (row.service_id, day)
        for row in calendar.itertuples()
        for day in pd.date_range(row.start_date, row.end_date)
        if getattr(row, day.day_name().lower()) == "1"
    }
    for row in exceptions.itertuples():
        pair = (row.service_id, pd.Timestamp(row.date))
        if row.exception_type == "1" and pair[1] in dates:
            pairs.add(pair)
        else:
            pairs.discard(pair)
    return pd.DataFrame(sorted(pairs), columns=["service_id", "date"])


def _trips_per_hour(trips, times, running) -> pd.DataFrame:
    """Trips that start in each hour on a usual weekday, Saturday and Sunday, both directions.

    The median of the dates, because one odd holiday would start the subway early on all Sundays.
    """
    first = times.sort_values("stop_sequence").drop_duplicates("trip_id")
    hour = first["departure_time"].str.split(":").str[0].astype(int)
    starts = trips.merge(pd.DataFrame({"trip_id": first["trip_id"], "hour": hour}), on="trip_id")
    counts = starts.groupby(["id", "service_id", "hour"]).size().rename("trips").reset_index()
    counts = counts.merge(running, on="service_id")
    # The schedule counts on past 24:00. From 2 AM on, that is the next service day here.
    next_day = counts["hour"] >= DAY_START + 24
    counts["date"] += pd.to_timedelta(next_day.astype(int), unit="D")
    counts["hour"] -= 24 * next_day

    # The first date is left out, because trips running over from the day before are missing.
    dates = pd.DatetimeIndex(running["date"].unique()).sort_values()[1:]
    per_date = counts.pivot_table("trips", "date", ["id", "hour"], aggfunc="sum")
    per_date = per_date.reindex(dates).fillna(0)
    usual = per_date.groupby(day_kind(dates)).median().stack(["id", "hour"])
    usual = usual[usual > 0].rename("trips").rename_axis(["kind", "route_id", "hour"])
    return usual.reset_index()


def _paths(trips, shapes, most=3) -> dict[str, str]:
    """The map lines of each route: its most used shapes in one direction, thinned out, as JSON."""
    outbound = trips[trips["direction_id"] == "0"]
    used = outbound.groupby(["id", "shape_id"]).size().rename("n").reset_index()
    used = used.sort_values("n", ascending=False).groupby("id").head(most)
    shapes = shapes[shapes["shape_id"].isin(used["shape_id"])].sort_values("shape_pt_sequence")
    points = {
        shape: group[["shape_pt_lon", "shape_pt_lat"]].to_numpy()
        for shape, group in shapes.groupby("shape_id")
    }
    return {
        route: json.dumps([thin(points[s]).round(4).tolist() for s in group["shape_id"]])
        for route, group in used.groupby("id")
    }


def thin(points: np.ndarray, tolerance: float = 0.0002) -> np.ndarray:
    """Drop points that lie within the tolerance of a straight line (Douglas-Peucker).

    0.0002 degrees is about 20 metres, which cannot be seen on a map of the whole city.
    """
    if len(points) < 3:
        return points
    start, end = points[0], points[-1]
    across = end - start
    length = np.hypot(*across)
    offset = points - start
    if length == 0:
        distance = np.hypot(offset[:, 0], offset[:, 1])
    else:
        distance = np.abs(across[0] * offset[:, 1] - across[1] * offset[:, 0]) / length
    furthest = int(distance.argmax())
    if distance[furthest] <= tolerance:
        return points[[0, -1]]
    left, right = thin(points[: furthest + 1], tolerance), thin(points[furthest:], tolerance)
    return np.concatenate([left[:-1], right])


def _stations(trips, times, stops, lines) -> pd.DataFrame:
    """The stations of each line in order, taken from its longest trip."""
    parts = []
    for line in sorted(lines):
        of_line = trips.loc[trips["id"] == line, "trip_id"]
        visits = times[times["trip_id"].isin(of_line)]
        longest = visits.groupby("trip_id").size().idxmax()
        visits = visits[visits["trip_id"] == longest].sort_values("stop_sequence")
        found = visits.merge(stops, on="stop_id")
        name = found["stop_name"].str.replace(r"( Station)?( -)? \w+ Platform.*$", "", regex=True)
        parts.append(
            pd.DataFrame(
                {
                    "route_id": line,
                    "position": range(len(found)),
                    "name": name.str.removesuffix(" -").str.removesuffix(" Station"),
                    "lat": found["stop_lat"].astype(float),
                    "lon": found["stop_lon"].astype(float),
                }
            )
        )
    return pd.concat(parts, ignore_index=True)
