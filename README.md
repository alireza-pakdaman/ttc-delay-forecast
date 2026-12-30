[![Map of the TTC, coloured by the chance of a delay at 5 PM with 20 cm of snow](docs/poster.webp)](https://alirezapakdaman.com/ttc-delay-forecast/)

# TTC Delay Forecast

Which subway lines, streetcars and buses in Toronto are most likely to be delayed, hour by hour for the next seven days. An unofficial forecast for the TTC, the city's public transit, made from the delays of the last five years, the current schedule and the weather.

**[Open the live demo](https://alirezapakdaman.com/ttc-delay-forecast/)** or [see what 20 cm of snow does to the network](https://alirezapakdaman.com/ttc-delay-forecast/#/?snow=20&temp=-8).

## What it shows

- The whole network on a map and as a ranked list, for any hour of the next week.
- "What if it snows?", with sliders for snow and temperature.
- A page for every route: the day ahead, and when, why and where it was delayed in the last twelve months.
- The chance of a delay, or the delays for every 100 trips. A busy line has more delays simply because it runs more trains.
- The delays of five minutes or more since 2014, month by month, and how good the forecast is.

![The forecast page: the route most likely to be delayed in one sentence, the days and hours to choose from, the map and the ranked list](docs/app.webp)

## How good is it?

I replayed December 2025 to November 2026 and forecast every hour with only what was known at the time: delay files that end two months earlier, and the weather as it was forecast the day before. The comparison is a plain average: how often the same route had a delay at the same hour on the same kind of day, over the year before.

| In the rush from 3 to 7 PM | Forecast | Plain average | At random |
| --- | --- | --- | --- |
| Of the 10 bus routes ranked highest, this many had a delay | 4.4 | 4.3 | 1.8 |
| Of the 3 streetcar routes ranked highest | 1.7 | 1.6 | 1.2 |

It finds the bad bus routes 2.4 times as often as chance, but so does a plain average: which routes are bad changes little from day to day. The difference is the weather. This is how many more bus delays there were than the plain average expected, and how many more the forecast said:

| | Hours | Happened | Forecast |
| --- | --- | --- | --- |
| 5 cm of new snow or more | 177 | +61% | +40% |
| -15 °C or colder | 114 | +26% | +30% |
| 33 °C or hotter | 21 | +42% | +64% |
| 5 mm of rain or more | 106 | +23% | +8% |
| All other hours | 8,350 | -7% | +1% |

Snow counts over the last 24 hours, and rain over the last three. The forecast here is one day ahead. Three days ahead, it still sees about half of the extra delays in snow, and a week ahead almost none.

It does not know what is happening right now, and it says nothing about a single stop or trip.

## How it works

```
city files, schedule ─┐
                      ├─ python -m ttc update ─ PostgreSQL ─ Flask API ─ React page
weather forecast ─────┘                                        │
                                                 python -m ttc export ─ GitHub Pages
```

1. **Clean.** 35 Excel and CSV files become one table. Their columns, delay codes and even their dates changed over the years. The older bus and streetcar files put a delay at 00:30 on the new date, the newer ones on the day before, because the TTC's day runs from 2 AM to 2 AM. In the bus file of 2021, July and August turned out to be a copy of the streetcar sheets.
2. **Learn what is normal.** For every route, kind of day and hour: on how many days of the last two years was there a delay of five minutes or more? Recent days count more, and every route is mixed with the pattern of all routes of its kind, a new route most of all.
3. **Learn what the day changes.** A Poisson regression on three years of hourly weather finds how much snow, cold, heat, rain and holidays change the number of delays. 10 cm of new snow means about 35% more on buses.
4. **Serve it.** The API sends both parts and the page puts them together: `chance = 1 - (1 - normal) ^ factor`. That is why the snow sliders need no server.

Every address of the API ends in `.json` and takes no parameters. The export saves each answer as a file, so GitHub Pages can stand in for the server. A workflow does that a few times a day with a new weather forecast, after the tests have passed.

## Run it

```bash
docker compose up
```

Then open http://localhost:8000. The first start downloads 140 MB from the city and takes a few minutes. Restart the app to update the forecast.

To work on it, with Python 3.12 or newer, Node 24 and a PostgreSQL database:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost/ttc
python -m ttc update
flask --app ttc.api run --port 8000 --debug
```

```bash
cd web
npm install
npm run dev
```

The tests are `pytest` and, in `web`, `npm test`. The API tests need an empty database of their own, named in `TEST_DATABASE_URL`, and are skipped without one.

## Where things are

| | |
| --- | --- |
| `ttc/download.py`, `ttc/clean.py` | the city's files, and one tidy table from them |
| `ttc/schedule.py`, `ttc/stations.py` | routes, map lines, stations and trips from the TTC schedule |
| `ttc/model.py` | the forecast |
| `ttc/evaluate.py` | the replay of the last twelve months |
| `ttc/pipeline.py`, `ttc/schema.sql` | everything in order, and the database |
| `ttc/api.py` | the API, and its export as files |
| `web/src/forecast.ts` | the last step of the forecast, in the browser |
| `web/src/components`, `web/src/pages` | the map, the charts and the pages |

## Limits

- The city publishes the reports of a month some weeks after it ends, so the newest ones are always missing.
- For buses the forecast is too sure of itself at the top: the hours it gave 23% had a delay in 17% of cases.
- The snow in cm is calculated from precipitation and temperature, and it can be far off. For January 25, 2026 it says 25 cm, and the airport measured 46.
- GitHub stops scheduled workflows after 60 days without a commit. The page then says that the forecast has run out and shows what is usual.

## Data

Contains information licensed under the [Open Government Licence – Toronto](https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/): the TTC delay data for the subway, light rail, streetcars and buses, the TTC routes and schedules, and the outline of the city. Weather data by [Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

This is a personal project and not affiliated with the TTC. The code is under the [MIT licence](LICENSE).
