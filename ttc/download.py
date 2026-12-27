"""Downloads: delay files and schedule from the City of Toronto, weather from Open-Meteo."""

import os
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from .service_day import TORONTO, today
from .settings import DATA

CITY = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
DELAYS = {
    "subway": "ttc-subway-delay-data",
    "lrt": "ttc-lrt-delay-data",
    "streetcar": "ttc-streetcar-delay-data",
    "bus": "ttc-bus-delay-data",
}
SCHEDULE = "ttc-routes-and-schedules"

WEATHER_PAST = "https://historical-forecast-api.open-meteo.com/v1/forecast"
WEATHER_COMING = "https://api.open-meteo.com/v1/forecast"
WEATHER_AS_FORECAST = "https://previous-runs-api.open-meteo.com/v1/forecast"
WEATHER_COLUMNS = ["temperature_2m", "precipitation", "rain"]


def _get(url: str, **params) -> requests.Response:
    response = requests.get(url, params=params, timeout=120)
    response.raise_for_status()
    return response


def _city_files(dataset: str) -> dict[str, dict]:
    """The data files the city lists for one data set, by name.

    XML and JSON copies, notes and code lists are skipped. The 2020 streetcar file is listed
    twice under the same name, so keying by name also keeps it from being counted twice.
    """
    resources = _get(CITY, id=dataset).json()["result"]["resources"]
    return {
        r["name"].strip(): r
        for r in resources
        if r["format"] in ("CSV", "XLSX", "ZIP")
        and not r.get("datastore_active")
        and not re.search("readme|code", r["name"], re.IGNORECASE)
    }


def _save(resource: dict, folder: Path) -> Path:
    """Download one file, unless the copy on disk is newer than the city's last change."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / resource["url"].rsplit("/", 1)[-1]
    changed = datetime.fromisoformat(resource["last_modified"] or resource["created"])
    changed = changed.replace(tzinfo=UTC).timestamp()
    if not path.exists() or path.stat().st_mtime < changed:
        part = path.with_suffix(".part")
        part.write_bytes(_get(resource["url"]).content)
        os.replace(part, path)
    return path


def delay_files() -> list[tuple[Path, str]]:
    """Every delay file, with the data set it belongs to."""
    return [
        (_save(resource, DATA / kind), kind)
        for kind, dataset in DELAYS.items()
        for resource in _city_files(dataset).values()
    ]


def schedule_file() -> Path:
    (resource,) = _city_files(SCHEDULE).values()
    return _save(resource, DATA)


def weather(start: date, end: date, days_ahead: int = 0) -> pd.DataFrame:
    """Hourly weather in local time: temperature in C, precipitation and rain in mm.

    With days_ahead, the weather as it was forecast that many days earlier. The backtest uses
    it, because the real weather is not known when a forecast is made.
    """
    suffix = f"_previous_day{days_ahead}" if days_ahead else ""
    hourly = ",".join(column + suffix for column in WEATHER_COLUMNS)
    # Asked for in UTC. In local time the service uses today's offset for summer and winter alike.
    place = {"latitude": 43.70, "longitude": -79.40, "timezone": "UTC"}

    if days_ahead:
        answers = [
            _get(WEATHER_AS_FORECAST, hourly=hourly, start_date=start, end_date=end, **place)
        ]
    else:
        recent = today() - timedelta(days=30)
        past = {"start_date": start, "end_date": recent}
        coming = {"start_date": recent + timedelta(days=1), "end_date": end}
        answers = [
            _get(WEATHER_PAST, hourly=hourly, **past, **place),
            _get(WEATHER_COMING, hourly=hourly, **coming, **place),
        ]

    parts = [pd.DataFrame(answer.json()["hourly"]) for answer in answers]
    table = pd.concat(parts, ignore_index=True)
    table.columns = ["time", "temperature", "precipitation", "rain"]
    table = table.dropna()
    hours = 24 * ((end - start).days + 1)
    if len(table) < 0.999 * hours:  # a day and a half may be missing in four years
        raise RuntimeError(
            "The weather has gaps. Without this check they would look like fine days."
        )
    return in_toronto(table)


def in_toronto(table: pd.DataFrame) -> pd.DataFrame:
    """From UTC to local time, with every hour once: in November one comes twice, in March one is
    missing.
    """
    utc = pd.to_datetime(table["time"], utc=True)
    local = utc.dt.tz_convert(TORONTO).dt.tz_localize(None).rename("time")
    amounts = {"temperature": "mean", "precipitation": "sum", "rain": "sum"}
    hourly = table.groupby(local).agg(amounts).asfreq("h")
    hourly["temperature"] = hourly["temperature"].ffill()
    return hourly.fillna(0).reset_index()
