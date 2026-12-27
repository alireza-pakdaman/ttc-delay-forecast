"""Turn the city's delay files into one tidy table.

The files go back to 2014, and their column names, date rules and delay codes changed on the
way. After this step every delay has a route, a service day, an hour, a length and a reason.
"""

import re
from pathlib import Path

import pandas as pd

from .service_day import DAY_START

COLUMNS = {
    "report date": "date",
    "date": "date",
    "time": "time",
    "route": "line",
    "line": "line",
    "location": "place",
    "station": "place",
    "incident": "cause",
    "code": "cause",
    "min delay": "minutes",
    "delay": "minutes",
    "vehicle": "vehicle",
}

LINES = {
    "YU": "1",
    "YUS": "1",
    "BD": "2",
    "B/D": "2",
    "SRT": "3",  # closed in 2023
    "SHP": "4",
    "EC": "5",
    "FW": "6",
}
NIGHT_STREETCARS = {"301", "304", "305", "306", "310", "312"}

# A delay code is built from parts: MFUI is M (miscellaneous), F (bus), UI (ill customer).
# The first letter is the department, the second the kind of vehicle, the rest the reason.
CODE = re.compile(r"([EPMST])[FTUX]([A-Z0-9]+)")
DEPARTMENTS = {
    "E": "Equipment fault",
    "P": "Track, signals or power",
    "S": "Security or police",
    "T": "Staff or operations",
    "M": "Other",
}
REASONS = {
    "Injury or illness": "MUI MUIR MI MIR MIS MIRS MIE MPR1 TOI PMEL PMST",
    "No operator available": "MESA MNOA MCSA MNCA TCNO TNOA TNIP TNCA",
    "Traffic or collision": "MUS MPI MAFR MTP TPD TPI PPD",
    "Diversion, shuttle or event": "MDV MSH MPR MEC",
    "Cleaning": "MSAN MCN MBIO",
    "Weather": "MWEA MFM PTIS PSIS",
    "Fire or smoke": "MS MFS MPLA MPLB MPLC",
    "Equipment fault": "MD MDD MODC MVIS POPO",
    "Track, signals or power": "MATC MSC MPF",
    "Security or police": "MPAA MPOL",
    "Staff or operations": "MTO MCL MTD",
}
REASON_OF = {code: reason for reason, codes in REASONS.items() for code in codes.split()}

PLACE_LIMIT = 22  # the city cuts names at this many characters


def read(path: Path, kind: str) -> pd.DataFrame:
    """Every row of one file under one set of column names, whatever the year.

    kind is the data set the file belongs to: subway, lrt, streetcar or bus.
    """
    if path.suffix == ".csv":
        sheets = [pd.read_csv(path, dtype=str)]
    else:
        sheets = pd.read_excel(path, sheet_name=None, dtype=str, engine="calamine").values()
    parts = []
    for sheet in sheets:
        names = [str(name).strip().lower() for name in sheet.columns]
        sheet.columns = [COLUMNS.get(name, name) for name in names]
        sheet = sheet[sorted(set(COLUMNS.values()))]
        parts.append(sheet.assign(calendar_date="report date" in names, kind=kind))
    return pd.concat(parts, ignore_index=True)


def cause(code: str) -> str | None:
    """The reason for a delay in plain words. Before 2025 bus and streetcar files have no codes."""
    match = CODE.fullmatch(code)
    if not match:
        return None
    department, reason = match.groups()
    return REASON_OF.get(department + reason, DEPARTMENTS[department])


def corner(place: str) -> str:
    """One name for a corner: "FINCH AND DRIFTWOOD" is also written the other way round."""
    streets = place.split(" AND ")
    return " AND ".join(sorted(streets)) if len(place) < PLACE_LIMIT else place


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per report, from the rows of all files together, streetcars before buses.

    Together, because the same row can be in two files: in the bus file of 2021, the sheets for
    July and August are a copy of the streetcar sheets. The bus reports of those two months are
    missing.
    """
    raw = raw.drop_duplicates(subset=[*sorted(set(COLUMNS.values()))])
    hour = pd.to_numeric(raw["time"].str.extract(r"^(\d{1,2}):")[0], errors="coerce")
    raw, hour = raw[hour.notna()], hour.dropna().astype(int)

    # Since 2020 the city files a delay at 00:30 under the day before, because its day starts at
    # 2 AM. The older bus and streetcar files, with a "Report Date", use the calendar date.
    # Everything here follows the service day.
    date = pd.to_datetime(raw["date"].str[:10])
    late = hour < DAY_START
    date = date.where(~(late & raw["calendar_date"]), date - pd.Timedelta(days=1))

    # The number decides between bus and streetcar: buses that replace a streetcar route are in
    # the bus file under its number. A report without a number stays with its file.
    rail = raw["kind"].isin(["subway", "lrt"])
    number = raw["line"].str.extract(r"^\s*0*([1-9]\d{0,2})(?!\d)")[0]
    number = number.mask(rail, raw["line"].str.strip().map(LINES))
    streetcar = number.str.fullmatch(r"5\d\d") | number.isin(NIGHT_STREETCARS)
    mode = raw["kind"].mask(number.notna(), "bus").mask(streetcar, "streetcar").mask(rail, "line")

    codes = raw["cause"].fillna("").str.strip().str.upper()
    place = raw["place"].str.strip().str.upper()
    minutes = pd.to_numeric(raw["minutes"], errors="coerce").fillna(0).clip(0, 999)
    return pd.DataFrame(
        {
            "mode": mode,
            "route_id": (mode + "-" + number).where(number.notna(), None),
            "service_date": date,
            "hour": hour + 24 * late,
            "minutes": minutes.astype(int),
            "cause": codes.map({code: cause(code) for code in codes.unique()}),
            "place": place.where(rail, place.map(corner, na_action="ignore")),
        }
    ).reset_index(drop=True)
