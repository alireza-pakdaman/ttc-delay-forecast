"""From the city's files to a filled database: download, clean, learn, check, load."""

from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta

import pandas as pd
from psycopg.types.json import Jsonb

from . import download, evaluate, model, stations, store
from .clean import clean, read
from .model import CONDITIONS, DELAY, FACTOR_MONTHS, FORECAST_DAYS, History
from .schedule import Schedule
from .service_day import HOURS, KINDS, TORONTO, today


def last_full_month(raw: pd.DataFrame) -> pd.Period:
    """The newest month that is complete in all four data sets, which the city does not replace at
    the same moment. A small one may have no delay on the very last day.
    """
    newest = pd.to_datetime(raw["date"].str[:10]).groupby(raw["kind"]).max().min()
    month = newest.to_period("M")
    return month if newest.day >= month.days_in_month - 2 else month - 1


def _usual(schedule: Schedule, history: History) -> pd.DataFrame:
    """Scheduled trips and the normal chance, per route, kind of day and hour."""
    chance, enough = model.normal(history, history.days[-1])
    known = [route for route, ok in zip(history.routes, enough, strict=True) if ok]
    keys = ["route_id", "kind", "hour"]
    cells = [range(len(KINDS)), HOURS]
    chance = pd.Series(
        chance[enough].ravel(),
        index=pd.MultiIndex.from_product([known, *cells], names=keys),
        name="chance",
    )
    every = pd.MultiIndex.from_product([schedule.routes["id"], *cells], names=keys)
    trips = schedule.trips.set_index(keys)["trips"].reindex(every, fill_value=0)
    return pd.concat([trips, chance.reindex(every)], axis=1).reset_index()


def update() -> None:
    files = download.delay_files()
    with ProcessPoolExecutor() as pool:  # reading Excel files is the slow part
        raw = pd.concat(pool.map(read, *zip(*files, strict=True)), ignore_index=True)
    delays = clean(raw)
    print(f"{len(delays):,} reports from {len(files)} files")

    schedule = Schedule(download.schedule_file())
    station = stations.match(delays["place"], delays["route_id"], schedule.stations)
    delays["place"] = delays["place"].where(delays["mode"] != "line", station)

    last = last_full_month(raw)
    counts = (delays["minutes"] >= DELAY) & delays["route_id"].isin(schedule.routes["id"])
    history = History.of(delays[counts], last.to_timestamp(how="end").normalize())

    months = evaluate.learning_months(last)
    before = timedelta(days=30)  # snow from before the first month may still be lying
    first_day = months[0].start_time.date() - before
    weather = download.weather(first_day, today() + timedelta(days=FORECAST_DAYS + 1))
    evidence = {month: model.evidence(history, weather, month) for month in months}
    effects = model.fit_effects([evidence[month] for month in months[-FACTOR_MONTHS:]])

    tested = pd.period_range(end=last, periods=evaluate.MONTHS, freq="M")
    as_forecast = download.weather(
        tested[0].start_time.date() - before, last.end_time.date() + timedelta(days=1), days_ahead=1
    )
    replayed = evaluate.replay(history, evidence, as_forecast)
    accuracy = evaluate.report(history, replayed, weather, schedule.trips)
    print(f"learned from {months[-FACTOR_MONTHS]} to {last}, checked on {tested[0]} to {last}")

    state = {
        "updated": datetime.now(TORONTO),
        "data_until": history.days[-1].date(),
        "effects": Jsonb(
            {mode: dict(zip(CONDITIONS, map(float, e), strict=True)) for mode, e in effects.items()}
        ),
        "accuracy": Jsonb(accuracy),
    }
    store.load(
        {
            "routes": schedule.routes.assign(paths=schedule.routes["id"].map(schedule.paths)),
            "stations": schedule.stations,
            "usual": _usual(schedule, history),
            "delays": delays,
            "weather": weather,
            "state": pd.DataFrame([state]),
        }
    )
    print("loaded")
