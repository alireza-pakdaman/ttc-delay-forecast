import { link, useAddress } from '../address';
import type { Forecast, RouteRecord, Routes } from '../api';
import { useApi } from '../api';
import { type Bar, Bars, Months, WeekGrid } from '../components/charts';
import { HourBar } from '../components/HourBar';
import { RouteMap } from '../components/NetworkMap';
import { Badge } from '../components/RouteName';
import { WhatIf } from '../components/WhatIf';
import { factorsAt, heat, outlook, percent, show } from '../forecast';
import { useSelection } from '../selection';
import { hourSpan } from '../time';
import { weatherAt, when } from './Now';

const KIND = { line: 'Line', streetcar: 'Streetcar', bus: 'Bus' };
const PLACE_LIMIT = 22; // the city cuts names at this many characters

/** One route: the forecast for each hour, and its last twelve months. */
export function RoutePage({ id }: { id: string }) {
  const network = useApi<Routes>('routes');
  const route = network.routes.find((r) => r.id === id);
  if (!route) return <p className="none">There is no route with this number in the current schedule.</p>;
  return <Found key={id} network={network} route={route} />;
}

function Found({ network, route }: { network: Routes; route: Routes['routes'][number] }) {
  const { params } = useAddress();
  const forecast = useApi<Forecast>('forecast');
  const record = useApi<RouteRecord>(`routes/${route.id}`);
  const selection = useSelection(forecast);
  const { day, hour, whatIf } = selection;
  const hours = Array.from({ length: 24 }, (_, at) =>
    outlook(forecast, route, day, at, factorsAt(forecast, day, at, whatIf)),
  );
  const now = hours[hour]!;
  const delays = record.causes.reduce((sum, cause) => sum + cause.delays, 0);
  const rows = route.mode === 'line' ? 10 : 8;

  return (
    <>
      <a className="back" href={link('', params)}>
        Whole network
      </a>
      <header className="headline route-title">
        <div>
          <p className="when">{when(selection)}</p>
          <h1>
            <Badge route={route} /> <span className="hidden">{KIND[route.mode]}</span> {route.name}
          </h1>
          <p>
            {!now.running ? (
              'Not running at this hour.'
            ) : now.chance === undefined ? (
              'This route is too new for a forecast.'
            ) : (
              <>
                A <b>{percent(now.chance)}</b> chance of a delay of five minutes or more {hourSpan(hour)}. Usually it is{' '}
                {percent(now.usual!)}.{now.per100 !== undefined && ` For every 100 trips, expect ${show(now.per100, 'trips')} delays.`}
              </>
            )}
          </p>
        </div>
        <RouteMap network={network} route={route} />
      </header>
      <HourBar
        forecast={forecast}
        selection={selection}
        values={hours.map((item) => (item.running ? (item.chance ?? 0) : 0))}
        colours={hours.map((item) => heat(item.chance, 'chance'))}
        usual={hours.map((item) => (item.running ? (item.usual ?? 0) : 0))}
        describe={(at) => {
          const item = hours[at]!;
          return !item.running || item.chance === undefined
            ? 'not running'
            : `${percent(item.chance)}, usually ${percent(item.usual!)}`;
        }}
      />
      <WhatIf whatIf={whatIf} factors={factorsAt(forecast, day, hour, whatIf)} weather={weatherAt(forecast, selection)} />
      {delays === 0 ? (
        <p className="none">No delays of five minutes or more in the last twelve months of reports.</p>
      ) : (
        <div className="cards">
          <section>
            <h2>Why</h2>
            <p>{delays.toLocaleString('en-CA')} delays in twelve months, and how long they typically were.</p>
            <Bars
              caption="Delays by reason"
              bars={record.causes
                .slice(0, 8)
                .map((c): Bar => ({ name: c.cause, value: c.delays, note: `${Math.round(c.typical)} min` }))}
            />
          </section>
          <section>
            <h2>Where</h2>
            <p>{route.mode === 'line' ? 'The stations named most often.' : 'The places named most often.'}</p>
            <Bars
              caption="Delays by place"
              bars={record.places.slice(0, rows).map((p) => ({ name: placeName(p.place), value: p.delays }))}
            />
          </section>
          <section>
            <h2>When</h2>
            <p>The stronger the colour, the more delays.</p>
            <WeekGrid week={record.week} />
          </section>
          <section>
            <h2>Better or worse?</h2>
            <Months title="Delays a month since 2014" months={record.months} />
          </section>
        </div>
      )}
    </>
  );
}

/** "LAWRENCE AND WESTON" to "Lawrence and Weston". Names that were cut get three dots. */
function placeName(place: string): string {
  if (place !== place.toUpperCase()) return place;
  const words = place.toLowerCase().replace(/(^|[\s(/.-])(\p{L})/gu, (_, before, letter) => before + letter.toUpperCase());
  return words.replace(/ And /g, ' and ') + (place.length >= PLACE_LIMIT ? '…' : '');
}
