from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from ttc import download
from ttc.download import in_toronto


def table(start):
    time = pd.date_range(start, periods=4, freq="h").strftime("%Y-%m-%dT%H:%M")
    return pd.DataFrame(
        {"time": time, "temperature": [1.0, 2.0, 3.0, 4.0], "precipitation": 0.5, "rain": 0.5}
    )


def test_weather_is_in_local_time_all_year():
    summer, winter = in_toronto(table("2026-07-01T16:00")), in_toronto(table("2026-01-01T17:00"))
    assert summer["time"][0] == pd.Timestamp("2026-07-01 12:00")
    assert winter["time"][0] == pd.Timestamp("2026-01-01 12:00")


def test_every_hour_is_there_once_when_the_clocks_change():
    spring = in_toronto(table("2026-03-08T05:00"))  # midnight, 1, 3 and 4 AM
    assert spring["time"].dt.hour.tolist() == [0, 1, 2, 3, 4]
    assert spring["temperature"].tolist() == [1, 2, 2, 3, 4]
    assert spring["precipitation"].sum() == 2
    autumn = in_toronto(table("2026-11-01T04:00"))  # midnight, 1, 1 and 2 AM
    assert autumn["time"].dt.hour.tolist() == [0, 1, 2]
    assert autumn["temperature"].tolist() == [1, 2.5, 4]
    assert autumn["precipitation"].sum() == 2


def test_a_missing_day_of_weather_stops_the_update(monkeypatch):
    time = pd.date_range("2026-01-01", "2026-12-31T23:00", freq="h")

    def year(missing):
        values = [1.0] * (len(time) - missing) + [None] * missing
        hourly = {"time": time.strftime("%Y-%m-%dT%H:%M")}
        hourly |= dict.fromkeys(["temperature_2m", "precipitation", "rain"], values)
        answer = SimpleNamespace(json=lambda: {"hourly": hourly})
        monkeypatch.setattr(download, "_get", lambda *_, **__: answer)
        return download.weather(date(2026, 1, 1), date(2026, 12, 31), days_ahead=1)

    assert year(missing=2)["precipitation"].sum() == len(time) - 2
    with pytest.raises(RuntimeError, match="gaps"):
        year(missing=24)
