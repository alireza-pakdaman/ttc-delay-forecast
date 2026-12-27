import type { CSSProperties } from 'react';
import type { Hours } from '../api';
import { dateName, hourName, hourTick, isLate } from '../time';

export interface Bar {
  name: string;
  value: number;
  /** A second number, in words, after the bar. */
  note?: string;
}

/** "1 delay" or "1,158 delays" */
export function delaysOf(count: number): string {
  return `${count.toLocaleString('en-CA')} ${count === 1 ? 'delay' : 'delays'}`;
}

/** Horizontal bars in a table, so that the numbers can be read without the bars. */
export function Bars({ caption, bars }: { caption: string; bars: Bar[] }) {
  const highest = Math.max(...bars.map((bar) => bar.value));
  return (
    <table className="bars">
      <caption className="hidden">{caption}</caption>
      <tbody>
        {bars.map(({ name, value, note }) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td className="bar" aria-hidden="true">
              <i style={{ width: `${(value / highest) * 100}%` }} />
            </td>
            <td>{value.toLocaleString('en-CA')}</td>
            {note !== undefined && <td className="note">{note}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const WEEK = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/** When delays happen: a row for each weekday and a column for each hour. */
export function WeekGrid({ week }: { week: Hours[] }) {
  // The few highest hours share the strongest colour, so that one of them cannot pale the rest.
  const highest = Math.max(1, week.flat().sort((a, b) => b - a)[4] ?? 1);
  return (
    <table className="week" aria-label="Delays by weekday and hour">
      <thead>
        <tr>
          <td />
          {week[0]?.map((_, hour) => (
            <th key={hour} scope="col">
              <span className={(hour + 2) % 6 ? 'hidden' : undefined}>{hourTick(hour)}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {week.map((hours, day) => (
          <tr key={WEEK[day]}>
            <th scope="row">{WEEK[day]?.slice(0, 3)}</th>
            {hours.map((delays, hour) => (
              <td
                key={hour}
                data-tip={`${WEEK[day]}${isLate(hour) ? ' night' : ''}, ${hourName(hour)}: ${delaysOf(delays)}`}
                style={{ '--share': Math.min(1, delays / highest) } as CSSProperties}
              >
                <span className="hidden">{delays}</span>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const FIRST_YEAR = 2014;

/** Delays a month since January 2014. */
export function Months({ title, months }: { title: string; months: number[] }) {
  const highest = Math.max(...months, 1);
  const name = (i: number) =>
    dateName(`${FIRST_YEAR + Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}-01`, {
      month: 'long',
      year: 'numeric',
    });
  return (
    <figure className="months">
      <figcaption>
        {title} <span>most: {highest.toLocaleString('en-CA')}</span>
      </figcaption>
      <div className="plot">
        {months.map((delays, i) => (
          <i
            key={i}
            data-tip={`${name(i)}: ${delaysOf(delays)}`}
            style={{ '--height': `${(delays / highest) * 100}%` } as CSSProperties}
          />
        ))}
      </div>
      <div className="years" aria-hidden="true">
        {months.map((_, i) =>
          i % 24 === 0 ? (
            <span key={i} style={{ left: `${(i / months.length) * 100}%` }}>
              {FIRST_YEAR + i / 12}
            </span>
          ) : null,
        )}
      </div>
    </figure>
  );
}
