import type { CSSProperties } from 'react';
import type { Accuracy, Condition, Forecast, Mode } from '../api';
import { useApi } from '../api';
import { percent } from '../forecast';
import { addDays, dateName } from '../time';

const MODES: { mode: Mode; name: string }[] = [
  { mode: 'bus', name: 'Buses' },
  { mode: 'streetcar', name: 'Streetcars' },
  { mode: 'line', name: 'Lines' },
];

const WEATHER: { condition: Condition; amount: number; name: string }[] = [
  { condition: 'snow', amount: 10, name: '10 cm of new snow' },
  { condition: 'cold', amount: 10, name: '20 °C below zero' },
  { condition: 'heat', amount: 4, name: '34 °C' },
  { condition: 'rain', amount: 10, name: '10 mm of rain in three hours' },
  { condition: 'holiday', amount: 1, name: 'A holiday, compared with a Sunday' },
];

/** How the forecast is made, and how it did when the last twelve months were forecast again. */
export function AccuracyPage() {
  const accuracy = useApi<Accuracy>('accuracy');
  const { effects } = useApi<Forecast>('forecast');
  const { bus, streetcar, line } = accuracy.modes;
  const months = [accuracy.from, accuracy.to].map((day) => dateName(day, { month: 'long', year: 'numeric' }));
  const highest = bus.calibration.filter(({ hours }) => hours >= 1000).at(-1)!;

  return (
    <article className="prose">
      <header className="headline">
        <h1>How good is it?</h1>
        <p>
          The test: forecast every hour from {months[0]} to {months[1]} again, with only what was known at the time. That
          is delay files that end two months earlier, and the weather as it was forecast the day before. Then compare it
          with what happened, and with a plain average of the year before.
        </p>
      </header>

      <section>
        <h2>It knows which routes are in for a bad afternoon</h2>
        <p>
          For each day, take the routes with the highest chance for the rush from 3 to 7 PM. How many of them had a delay
          of five minutes or more?
        </p>
        <Picks title={`The top ${bus.top} buses`} result={bus} />
        <Picks title={`The top ${streetcar.top} streetcars`} result={streetcar} />
        <Picks title="The top line, share of days" result={line} />
        <p>
          The plain average does almost as well here. Which routes are bad changes little from day to day, and both know
          that.
        </p>
      </section>

      <section>
        <h2>It helps most when it snows</h2>
        <SnowDays accuracy={accuracy} />
      </section>

      <section>
        <h2>When it says 10%, does it happen 10% of the time?</h2>
        <p>
          Yes, close to it. Above that it is too sure of itself for buses: the hours it gave {percent(highest.said)} had a
          delay in {percent(highest.happened)} of cases.
        </p>
        <Calibration accuracy={accuracy} />
      </section>

      <section>
        <h2>How it works</h2>
        <p>
          <b>First, what is normal.</b> For every route, kind of day and hour: how often was there a delay of five minutes
          or more? Recent days count more. A route with few reports leans on the pattern of all routes like it.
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
          The chance on the map is the normal one, moved by the day. The code is{' '}
          <a href="https://github.com/alireza-pakdaman/ttc-delay-forecast">on GitHub</a>.
        </p>
      </section>

      <section>
        <h2>What it cannot do</h2>
        <ul>
          <li>It does not know what is happening right now. An accident or a signal failure is not in it.</li>
          <li>It is about a whole route for a whole hour, not about your stop or your trip.</li>
          <li>It only knows the delays the TTC logged, and gets them weeks later, when the city publishes the month.</li>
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
            <td>{top === 1 ? percent(value) : `${value.toFixed(1)} of ${top}`}</td>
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

const TICKS = [0, 100, 200, 300, 400];
const at = (value: number) => ({ left: `${(value / TICKS.at(-1)!) * 100}%` });
const mean = (values: number[]) => values.reduce((sum, value) => sum + value, 0) / values.length;

function SnowDays({ accuracy }: { accuracy: Accuracy }) {
  const { daily } = accuracy.modes.bus;
  const days = accuracy.snow.flatMap((snow, i) => (snow >= accuracy.snow_day ? [i] : []));
  const miss = (name: 'forecast' | 'average') =>
    Math.round(mean(days.map((i) => Math.abs(daily[name][i]! - daily.happened[i]!))));
  return (
    <>
      <p>
        There were {days.length} days with {accuracy.snow_day} cm of snow or more. This counts the hours with a delay,
        added up over all bus routes. The forecast was off by {miss('forecast')} on average, the plain average by{' '}
        {miss('average')}.
      </p>
      <div className="snow-days">
        <ul className="legend">
          {SERIES.map(({ key, name }) => (
            <li key={key} className={key}>
              {name}
            </li>
          ))}
        </ul>
        <table>
          <caption className="hidden">Hours with a delay on snow days, all bus routes</caption>
          <tbody>
            {days.map((i) => {
              const values = SERIES.map(({ key, name }) => ({ key, name, value: Math.round(daily[key][i]!) }));
              const text = values.map(({ name, value }) => `${name.toLowerCase()} ${value}`).join(', ');
              const date = dateName(addDays(accuracy.from, i), { month: 'short', day: 'numeric' });
              return (
                <tr key={i}>
                  <th scope="row">{date}</th>
                  <td>{Math.round(accuracy.snow[i]!)} cm</td>
                  <td className="dots" data-tip={`${date}: ${text}`}>
                    <span className="hidden">{text}</span>
                    {values.map(({ key, value }) => (
                      <i key={key} className={key} style={at(value)} />
                    ))}
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot aria-hidden="true">
            <tr>
              <td colSpan={2} />
              <td className="axis">
                {TICKS.map((tick) => (
                  <span key={tick} style={at(tick)}>
                    {tick}
                  </span>
                ))}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
    </>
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
