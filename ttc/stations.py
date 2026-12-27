"""Match the station names in the delay files to the stations of the schedule.

The files cut names at 22 characters and add notes: "KIPLING STATION - PLAT",
"UNION STATION TO KING". The station is always named first.
"""

import re

import pandas as pd

# Names the city writes differently, or that changed.
ALIASES = {
    "DUNDAS WEST": "DUNDAS WEST",
    "DUNDAS": "TMU",
    "EGLINTON WEST": "CEDARVALE",
    "MT DENNIS": "MOUNT DENNIS",
    "NORTH YORK CTR": "NORTH YORK CENTRE",
    "SCIENCE CENTRE": "DON VALLEY",
    "SHEPPARD WEST": "SHEPPARD WEST",
    "SHEPPARD": "SHEPPARD YONGE",
    "VAUGHAN MC": "VAUGHAN METROPOLITAN CENTRE",
    "VMC": "VAUGHAN METROPOLITAN CENTRE",
    "JANE FWLRT": "JANE AND FINCH",
}


def _plain(text: str) -> str:
    text = re.sub(r"[^A-Z0-9 ]", " ", text.upper().replace("'", "").replace("&", ""))
    return re.sub(r" +", " ", text).strip()


def match(places: pd.Series, routes: pd.Series, stations: pd.DataFrame) -> pd.Series:
    """The station each row names, or None. A longer name wins: "St Clair West" over "St Clair"."""
    names = {
        route: sorted(((_plain(name), name) for name in group["name"]), key=lambda n: -len(n[0]))
        for route, group in stations.groupby("route_id")
    }
    aliases = sorted(ALIASES, key=len, reverse=True)

    def find(place: str, route: str) -> str | None:
        text = _plain(place)
        for alias in aliases:
            if re.match(rf"{alias}\b", text):
                text = ALIASES[alias] + text[len(alias) :]
                break
        return next((name for plain, name in names[route] if re.match(rf"{plain}\b", text)), None)

    rows = pd.DataFrame({"place": places, "route": routes}).dropna()
    rows = rows[rows["route"].isin(names)]
    pairs = list(rows.itertuples(index=False, name=None))
    found = {pair: find(*pair) for pair in set(pairs)}
    station = pd.Series([found[pair] for pair in pairs], index=rows.index, dtype=object)
    return station.reindex(places.index).where(lambda s: s.notna(), None)
