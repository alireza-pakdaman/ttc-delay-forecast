import { useState } from 'react';
import { link, useAddress } from '../address';
import type { History, Mode, Routes } from '../api';
import { useApi } from '../api';
import { Bars, Months, WeekGrid } from '../components/charts';
import { Badge } from '../components/RouteName';
import { useTitle } from '../title';

const MODES: Record<Mode, string> = {
  bus: 'Buses',
  streetcar: 'Streetcars',
  line: 'Subway and light rail',
};
const FIRST = 15;

/** What all the reports say together. */
export function HistoryPage() {
  const history = useApi<History>('history');
  const network = useApi<Routes>('routes');
  const { params } = useAddress();
  const [open, setOpen] = useState(false);
  useTitle('History');
  const routes = new Map(network.routes.map((route) => [route.id, route]));
  const ranked = history.routes.flatMap((row) => {
    const route = routes.get(row.id);
    return route ? [{ ...row, route }] : [];
  });

  return (
    <>
      <header className="headline">
        <h1>{history.reports.toLocaleString('en-CA')} delay reports since 2014</h1>
        <p>
          The TTC logs its delays, and the city publishes the list once a month. The charts count delays of five minutes
          or more.
        </p>
      </header>
      <section className="small-multiples">
        <h2>Delays a month</h2>
        {(Object.keys(MODES) as Mode[]).map((mode) => (
          <Months key={mode} title={MODES[mode]} months={history.months[mode]} />
        ))}
        <p className="none">
          Subway and light rail rise from December 2025, mostly because of two new light rail lines: 6 opened in December
          2025 and 5 in February 2026. Two gaps are in the city's own files: no bus reports for July and August 2021, and
          few for streetcars before March 2014.
        </p>
      </section>
      <div className="cards">
        <section>
          <h2>When</h2>
          <p>All routes, last twelve months. The stronger the colour, the more delays.</p>
          <WeekGrid week={history.week} />
        </section>
        {(Object.keys(MODES) as Mode[]).map((mode) => (
          <section key={mode}>
            <h2>Why: {MODES[mode].toLowerCase()}</h2>
            <Bars
              caption={`Delays by reason, ${MODES[mode]}`}
              bars={history.causes
                .filter((cause) => cause.mode === mode)
                .slice(0, 6)
                .map((cause) => ({ name: cause.cause, value: cause.delays }))}
            />
          </section>
        ))}
      </div>
      <section className="most">
        <h2>Routes with the most delays in the last twelve months</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Route</th>
              <th scope="col">Delays</th>
              <th scope="col">Typical delay</th>
              <th scope="col">Most common reason</th>
            </tr>
          </thead>
          <tbody>
            {ranked.slice(0, open ? undefined : FIRST).map(({ route, delays, typical, cause }) => (
              <tr key={route.id}>
                <th scope="row">
                  <a href={link(`route/${route.id}`, params)}>
                    <Badge route={route} /> {route.name}
                  </a>
                </th>
                <td>{delays.toLocaleString('en-CA')}</td>
                <td>{Math.round(typical)} min</td>
                <td>{cause}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button type="button" className="more" onClick={() => setOpen(!open)}>
          {open ? 'Show fewer' : `Show all ${ranked.length}`}
        </button>
      </section>
    </>
  );
}
