DROP TABLE IF EXISTS delays, usual, stations, routes, weather, state;

-- Routes in the current schedule.
CREATE TABLE routes (
    id      text PRIMARY KEY,  -- line-1, streetcar-504, bus-52
    mode    text NOT NULL CHECK (mode IN ('line', 'streetcar', 'bus')),
    number  text NOT NULL,
    name    text NOT NULL,
    paths   jsonb NOT NULL     -- lines on the map: [[[lon, lat], ...], ...]
);

CREATE TABLE stations (
    route_id  text REFERENCES routes,
    position  smallint,        -- order along the line
    name      text NOT NULL,
    lat       real NOT NULL,
    lon       real NOT NULL,
    PRIMARY KEY (route_id, position)
);

-- What is normal for a route at each hour of a weekday (0), Saturday (1) or Sunday (2).
CREATE TABLE usual (
    route_id  text REFERENCES routes,
    kind      smallint,
    hour      smallint,        -- 2 to 25: a service day runs from 2 AM to 2 AM
    trips     real NOT NULL,   -- scheduled trips that start in this hour
    chance    real,            -- of a delay of 5 minutes or more. Empty with too few reports.
    PRIMARY KEY (route_id, kind, hour)
);

-- One row per report. route_id is empty when the report names no single route, and it can name
-- a route that no longer runs, so it does not reference routes.
CREATE TABLE delays (
    mode          text NOT NULL,
    route_id      text,
    service_date  date NOT NULL,
    hour          smallint NOT NULL,
    minutes       smallint NOT NULL,
    cause         text,        -- known for lines, and for buses and streetcars since 2025
    place         text         -- the station for lines, otherwise as written by the city
);

CREATE TABLE weather (
    time           timestamp PRIMARY KEY,  -- local time
    temperature    real NOT NULL,          -- C
    precipitation  real NOT NULL,          -- mm of water, rain and snow together
    rain           real NOT NULL           -- mm
);

-- One row about the last update.
CREATE TABLE state (
    updated     timestamptz NOT NULL,
    data_until  date NOT NULL,
    effects     jsonb NOT NULL,  -- what one unit of each condition does, per mode
    accuracy    jsonb NOT NULL   -- how the forecast did over the last twelve months
);
