import type { CSSProperties } from 'react';
import type { Accuracy, Condition, Forecast, Mode } from '../api';
import { useApi } from '../api';
import { percent } from '../forecast';
import { dateName } from '../time';
import { useTitle } from '../title';

const MODES: { mode: Mode; name: string }[] = [
  { mode: 'bus', name: 'Buses' },
  { mode: 'streetcar', name: 'Streetcars' },
  { mode: 'line', name: 'Subway and light rail' },
];

const WEATHER: { condition: Condition; amount: number; name: string }[] = [
  { condition: 'snow', amount: 10, name: '10 cm of new snow' },
  { condition: 'cold', amount: 10, name: '20 °C below zero' },
  { condition: 'heat', amount: 4, name: '34 °C' },
  { condition: 'rain', amount: 10, name: '10 mm of rain in three hours' },
  { condition: 'holiday', amount: 1, name: 'A holiday, compared with a Sunday' },
];

/** How the forecast is made, and how it did in a replay of the last twelve months. */
export function AccuracyPage() {
  const accuracy = useApi<Accuracy>('accuracy');
  const { effects } = useApi<Forecast>('forecast');
  const { bus, streetcar, line } = accuracy.modes;
  const months = [accuracy.from, accuracy.to].map((day) => dateName(day, { month: 'long', year: 'numeric' }));
  const highest = bus.calibration.filter(({ hours }) => hours >= 1000).at(-1)!;
  useTitle('How good is it?');

  return (
    <article className="prose">
      <header className="headline">
        <h1>How good is it?</h1>
        <p>
          The test: replay {months[0]} to {months[1]} and forecast every hour with only what was known at the time. That
          means delay files that end two months earlier, and the weather as it was forecast the day before. Then compare
          it with what happened, and with a plain average: how often the same route had a delay at the same hour on the
          same kind of day, over the year before.
        </p>
      </header>

      <section>
        <h2>Does it pick the right routes?</h2>
        <p>
          For each day, take the routes with the highest chance for the rush from 3 to 7 PM. How many of them had a delay
          of five minutes or more?
        </p>
        <Picks title={`The top ${bus.top} bus routes`} result={bus} />
        <Picks title={`The top ${streetcar.top} streetcar routes`} result={streetcar} />
        <p>
          For buses that is {(bus.picks.forecast / bus.picks.random).toFixed(1)} times as often as chance. The plain average
          does almost as well: which routes are bad changes little from day to day, and both know that. There are only five
          subway and light rail lines, and both always put Line 1 first. It had a delay on {percent(line.picks.forecast)} of
          the afternoons.
        </p>
      </section>

      <section>
        <h2>Does it see bad weather coming?</h2>
        <p>
          Better than a plain average, which knows no weather. The chart shows how many more bus delays there were than
          that average expected, and how many more the forecast said. It expects too little from snow and rain.
        </p>
        <WeatherChart weather={bus.weather} />
        <p>
          The worst day for buses was {dateName(bus.worst.date, { dateStyle: 'long' })}
          {bus.worst.snow >= 1 && `, with about ${Math.round(bus.worst.snow)} cm of snow`}. Added up over all routes,{' '}
          {Math.round(bus.worst.happened)} hours had a delay. The forecast said {Math.round(bus.worst.forecast)}, the plain
          average {Math.round(bus.worst.average)}.
        </p>
      </section>

      <section>
        <h2>When it says 10%, does it happen 10% of the time?</h2>
        <p>
          Yes, close to it. Above that it is too sure of itself for buses: the hours it gave {percent(highest.said)} had a
          delay in {percent(highest.happened)} of cases. Each dot is a group of hours that got about the same chance. On the
          dashed line, delays came as often as the forecast said.
        </p>
        <Calibration accuracy={accuracy} />
      </section>

      <section>
        <h2>How it works</h2>
        <p>
          <b>First, what is normal.</b> For every route, kind of day and hour: on how many days of the last two years was
          there a delay of five minutes or more? Recent days count more. Every route leans on the pattern of all routes
          like it, a new route most of all.
        </p>
        <p>
          <b>Then, what the day changes.</b> Three years of reports, set against hourly weather, show what snow, cold,
          heat, rain and holidays do to the number of delays.
        </p>
        <div className="scroll">
          <table className="effects">
            <thead>
              <tr>
                <td />
                {MODES.map(({ mode, name }) => (
                  <th key={mode} scope="col">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {WEATHER.map(({ condition, amount, name }) => (
                <tr key={condition}>
                  <th scope="row">{name}</th>
                  {MODES.map(({ mode }) => {
                    const change = Math.round((Math.exp(effects[mode][condition] * amount) - 1) * 100);
                    return <td key={mode}>{`${change > 0 ? '+' : ''}${change}%`}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          The chance on the map is the normal one, raised or lowered by the weather and by holidays. The code is{' '}
          <a href="https://github.com/alireza-pakdaman/ttc-delay-forecast">on GitHub</a>.
        </p>
      </section>

      <section>
        <h2>What it cannot do</h2>
        <ul>
          <li>It does not know what is happening right now. An accident or a signal failure is not in it.</li>
          <li>It is about a whole route for a whole hour, not about your stop or your trip.</li>
          <li>It only knows the delays the TTC logged, and gets them weeks later, when the city publishes the month.</li>
          <li>
            The test is about the next day. Snow is hard to see coming: a week ahead, the forecast is about as good as the
            plain average.
          </li>
          <li>On an ordinary day, a plain average is about as good.</li>
        </ul>
      </section>
    </article>
  );
}

function Picks({ title, result: { top, picks } }: { title: string; result: Accuracy['modes'][Mode] }) {
  const rows = [
    { name: 'Forecast', value: picks.forecast },
    { name: 'Plain average', value: picks.average },
    { name: 'Picked at random', value: picks.random },
  ];
  return (
    <table className="picks">
      <caption>{title}</caption>
      <tbody>
        {rows.map(({ name, value }, i) => (
          <tr key={name} className={i === 0 ? 'strong' : undefined}>
            <th scope="row">{name}</th>
            <td className="bar" aria-hidden="true">
              <i style={{ width: `${(value / top) * 100}%` }} />
            </td>
            <td>{`${value.toFixed(1)} of ${top}`}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const SERIES = [
  { key: 'happened', name: 'Happened' },
  { key: 'forecast', name: 'Forecast' },
  { key: 'average', name: 'Plain average' },
] as const;

const HOURS = {
  snow: 'Snow, 5 cm or more',
  cold: 'Cold, -15° or below',
  heat: 'Heat, 33° or above',
  rain: 'Rain, 5 mm or more',
  other: 'All other hours',
};
const STEP = 25;

/** For each kind of weather, how far the delays and the forecast were from the plain average, in %. */
function WeatherChart({ weather }: { weather: Accuracy['modes'][Mode]['weather'] }) {
  const rows = (Object.keys(HOURS) as (keyof typeof HOURS)[]).map((key) => {
    const { hours, average, ...found } = weather[key];
    const change = (value: number) => Math.round((value / average - 1) * 100);
    return { key, hours, happened: change(found.happened), forecast: change(found.forecast), average: 0 };
  });
  const all = rows.flatMap(({ happened, forecast }) => [happened, forecast]);
  const low = Math.min(-10, ...all);
  const high = Math.ceil(Math.max(...all) / STEP) * STEP;
  const at = (value: number) => ({ left: `${((value - low) / (high - low)) * 100}%` });
  const signed = (value: number) => `${value > 0 ? '+' : ''}${value}%`;
  return (
    <div className="weather-chart">
      <ul className="legend">
        {SERIES.map(({ key, name }) => (
          <li key={key} className={key}>
            {name}
          </li>
        ))}
      </ul>
      <table aria-label="Bus delays in bad weather, compared with the plain average">
        <tbody>
          {rows.map((row) => {
            const text = `Happened ${signed(row.happened)}, forecast ${signed(row.forecast)}`;
            return (
              <tr key={row.key}>
                <th scope="row">
                  {HOURS[row.key]} <span>{row.hours.toLocaleString('en-CA')} hours</span>
                </th>
                <td className="dots" data-tip={text}>
                  <span className="hidden">{text}</span>
                  {SERIES.map(({ key }) => (
                    <i key={key} className={key} style={at(row[key])} />
                  ))}
                </td>
              </tr>
            );
          })}
        </tbody>
        <tfoot aria-hidden="true">
          <tr>
            <td />
            <td className="axis">
              {Array.from({ length: high / STEP + 1 }, (_, i) => i * STEP).map((tick) => (
                <span key={tick} style={at(tick)}>
                  {signed(tick)}
                </span>
              ))}
            </td>
          </tr>
        </tfoot>
      </table>
      <p className="none">Snow counts over the last 24 hours, rain over the last three.</p>
    </div>
  );
}

const LIMIT = 0.4;

function Calibration({ accuracy }: { accuracy: Accuracy }) {
  return (
    <div className="calibration">
      {MODES.map(({ mode, name }) => (
        <figure key={mode}>
          <figcaption>{name}</figcaption>
          <div className="plot">
            <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              <path d="M0 100L100 0" />
            </svg>
            {accuracy.modes[mode].calibration
              .filter(({ hours }) => hours >= 200)
              .map(({ said, happened, hours }) => (
                <i
                  key={said}
                  data-tip={`Said ${percent(said)}, happened ${percent(happened)} (${hours.toLocaleString('en-CA')} hours)`}
                  style={{ left: `${(said / LIMIT) * 100}%`, bottom: `${(happened / LIMIT) * 100}%` } as CSSProperties}
                />
              ))}
            <span className="y">{percent(LIMIT)} happened</span>
            <span className="x">{percent(LIMIT)} said</span>
          </div>
        </figure>
      ))}
    </div>
  );
}
