import pandas as pd
import pytest

from ttc.clean import cause, clean, read

OLD = """Report Date,Route,Time,Day,Location,Incident,Min Delay,Min Gap,Direction,Vehicle
2019-05-04,52,00:30,Saturday,LAWRENCE STATION,Mechanical,12,24,E/B,8001
2019-05-04,504,17:10,Saturday,KING AND SPADINA,Held By,6,12,W/B,4400
"""
NEW = """Date,Line,Time,Day,Station,Code,Min Delay,Min Gap,Bound,Vehicle
2026-05-04,52 LAWRENCE WEST,00:30,Monday,Lawrence Station ,MFSAN,12,24,E,8001
2026-05-04,,17:10,Monday,ARROW GARAGE,EFB,,0,,0
"""


def tidy(tmp_path, **files):
    parts = []
    for kind, text in files.items():
        path = tmp_path / f"{kind}.csv"
        path.write_text(text)
        parts.append(read(path, kind))
    return clean(pd.concat(parts, ignore_index=True))


def test_old_and_new_files_end_up_alike(tmp_path):
    old, new = tidy(tmp_path, bus=OLD).iloc[0], tidy(tmp_path, bus=NEW).iloc[0]
    assert old.route_id == new.route_id == "bus-52"
    assert old.minutes == new.minutes == 12
    assert old.place == new.place == "LAWRENCE STATION"
    assert pd.isna(old.cause)  # no codes before 2025
    assert new.cause == "Cleaning"


def test_after_midnight_still_belongs_to_the_day_before(tmp_path):
    # The old files use the calendar date, the new ones already have the service day.
    old, new = tidy(tmp_path, bus=OLD).iloc[0], tidy(tmp_path, bus=NEW).iloc[0]
    assert (old.service_date, old.hour) == (pd.Timestamp("2019-05-03"), 24)
    assert (new.service_date, new.hour) == (pd.Timestamp("2026-05-04"), 24)


def test_the_number_decides_between_bus_and_streetcar(tmp_path):
    table = tidy(tmp_path, bus=OLD)
    assert table["mode"].tolist() == ["bus", "streetcar"]
    assert table["route_id"].tolist() == ["bus-52", "streetcar-504"]
    assert pd.isna(tidy(tmp_path, bus=OLD.replace(",52,", ",0,")).iloc[0].route_id)


def test_a_report_without_a_number_or_delay_is_kept(tmp_path):
    garage = tidy(tmp_path, bus=NEW).iloc[1]
    assert garage["mode"] == "bus"
    assert pd.isna(garage.route_id)
    assert garage.minutes == 0


def test_a_corner_has_one_name(tmp_path):
    turned = OLD.replace("KING AND SPADINA", "SPADINA AND KING")
    cut = OLD.replace("KING AND SPADINA", "SPADINA AND QUEENS QUA")  # may be a longer name
    assert tidy(tmp_path, bus=turned).iloc[1].place == "KING AND SPADINA"
    assert tidy(tmp_path, bus=cut).iloc[1].place == "SPADINA AND QUEENS QUA"


def test_a_row_in_two_files_counts_once(tmp_path):
    assert len(tidy(tmp_path, streetcar=OLD, bus=OLD)) == 2


def test_subway_lines(tmp_path):
    header = "Date,Time,Day,Station,Code,Min Delay,Min Gap,Bound,Line,Vehicle\n"
    rows = [
        f"2024-01-02,08:0{i},Tuesday,BLOOR STATION,MUI,5,8,N,{line},5400"
        for i, line in enumerate(["YU", "BD", "YU/BD", "SHP", "SRT"])
    ]
    table = tidy(tmp_path, subway=header + "\n".join(rows))
    assert table["route_id"].dropna().tolist() == [
        "line-1",
        "line-2",
        "line-4",
        "line-3",  # closed in 2023
    ]
    assert set(table["mode"]) == {"line"}


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        ("MUIR", "Injury or illness"),  # ill customer on a train
        ("MFUIR", "Injury or illness"),  # the same on a bus
        ("SUDP", "Security or police"),
        ("PTOV", "Track, signals or power"),  # overhead wire of a streetcar
        ("EFO", "Equipment fault"),
        ("MTAFR", "Traffic or collision"),  # a car on the tracks
        ("MTPOL", "Security or police"),
        ("PUOPO", "Equipment fault"),  # filed under tracks, but it is a camera at the train door
        ("Mechanical", None),
        ("", None),
    ],
)
def test_causes(code, reason):
    assert cause(code) == reason
