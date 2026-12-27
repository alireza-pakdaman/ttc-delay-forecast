from zipfile import ZipFile

import numpy as np
import pandas as pd

from ttc.schedule import Schedule, thin
from ttc.service_day import SUNDAY, WEEKDAY
from ttc.stations import match

LINES = {"1": "Line 1", "2": "Line 2", "4": "Line 4", "5": "Line 5", "6": "Line 6"}


def feed(path, trips, lines=tuple(LINES)):
    """A tiny GTFS file. trips: route, service, first departure, second departure."""
    routes = [f"{n},{n},{name},1" for n, name in LINES.items()] + ["52,52,Lawrence West,3"]
    trips = [(n, "wk", "08:00:00", "08:10:00") for n in lines] + trips
    tables = {
        "routes": ["route_id,route_short_name,route_long_name,route_type", *routes],
        "trips": ["route_id,service_id,trip_id,direction_id,shape_id"]
        + [f"{route},{service},t{i},0,s1" for i, (route, service, *_) in enumerate(trips)],
        "stop_times": ["trip_id,departure_time,stop_id,stop_sequence"]
        + [f"t{i},{t},{k},{k}" for i, trip in enumerate(trips) for k, t in enumerate(trip[2:], 1)],
        "stops": [
            "stop_id,stop_name,stop_lat,stop_lon",
            "1,St Clair West Station - Southbound Platform,43.68,-79.41",
            "2,St Clair Station - Southbound Platform,43.69,-79.39",
        ],
        "shapes": [
            "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence",
            "s1,43.68,-79.41,1",
            "s1,43.69,-79.39,2",
        ],
        "calendar": [
            "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date",
            "wk,1,1,1,1,1,0,0,20261102,20261115",
            "su,0,0,0,0,0,0,1,20261102,20261115",
        ],
        "calendar_dates": ["service_id,date,exception_type", "wk,20261104,2", "su,20261104,1"],
    }
    with ZipFile(path, "w") as archive:
        for name, lines in tables.items():
            archive.writestr(f"{name}.txt", "\n".join(lines))
    return Schedule(path)


def trips_of(schedule, kind):
    found = schedule.trips[(schedule.trips.route_id == "bus-52") & (schedule.trips.kind == kind)]
    return found.set_index("hour")["trips"].to_dict()


def test_trips_per_hour_of_a_usual_day(tmp_path):
    schedule = feed(
        tmp_path / "gtfs.zip",
        [
            ("52", "wk", "7:05:00", "07:20:00"),
            ("52", "wk", "7:35:00", "07:50:00"),
            ("52", "su", "25:30:00", "25:50:00"),
        ],
    )
    # One of the nine weekdays runs the Sunday service. That does not change the usual one.
    assert trips_of(schedule, WEEKDAY) == {7: 2}
    assert trips_of(schedule, SUNDAY) == {25: 1}


def test_after_2_am_a_trip_counts_for_the_next_day(tmp_path):
    schedule = feed(tmp_path / "gtfs.zip", [("52", "wk", "26:30:00", "26:50:00")])
    # Monday's trip at 26:30 runs on Tuesday at 2:30.
    assert trips_of(schedule, WEEKDAY) == {2: 1}
    assert trips_of(schedule, SUNDAY) == {}


def test_routes_and_stations(tmp_path):
    schedule = feed(tmp_path / "gtfs.zip", [("52", "wk", "7:05:00", "07:20:00")])
    route = schedule.routes.set_index("id").loc["bus-52"]
    assert (route["mode"], route["number"], route["name"]) == ("bus", "52", "Lawrence West")
    line = schedule.stations[schedule.stations.route_id == "line-1"]
    assert line["name"].tolist() == ["St Clair West", "St Clair"]


def test_a_route_without_a_trip_is_left_out(tmp_path):
    schedule = feed(tmp_path / "gtfs.zip", [], lines=("1", "2"))
    assert schedule.routes["id"].tolist() == ["line-1", "line-2"]
    assert schedule.stations["route_id"].unique().tolist() == ["line-1", "line-2"]


def test_thin_keeps_corners_and_drops_points_on_the_way():
    path = np.array([[0, 0], [1, 0.00001], [2, 0], [2, 1], [2, 2]], dtype=float)
    assert thin(path).tolist() == [[0, 0], [2, 0], [2, 2]]


def test_station_names_as_the_city_writes_them():
    names = ["St Clair", "St Clair West", "TMU", "Sheppard-Yonge", "Sheppard West", "Queen's Park"]
    names += ["Vaughan Metropolitan Centre"]
    stations = pd.DataFrame({"route_id": "line-1", "name": names})
    places = pd.Series(
        [
            "ST CLAIR WEST STATION",
            "ST. CLAIR STATION",
            "DUNDAS STATION",
            "SHEPPARD TO UNION",
            "SHEPPARD WEST STATION",
            "QUEEN'S PARK STATION",
            "VAUGHAN MC STATION",
            "GUNN BUILDING",
            None,
        ]
    )
    found = match(places, pd.Series("line-1", index=places.index), stations)
    assert found.tolist() == [
        "St Clair West",
        "St Clair",
        "TMU",
        "Sheppard-Yonge",
        "Sheppard West",
        "Queen's Park",
        "Vaughan Metropolitan Centre",
        None,
        None,
    ]
