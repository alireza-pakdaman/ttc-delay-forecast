import { type CSSProperties, type PointerEvent, useEffect, useRef, useState } from 'react';
import type { Forecast, Hours } from '../api';
import { type Selection, selectTime } from '../selection';
import { dateName, dayName, hourName, hourTick } from '../time';

interface Props {
  forecast: Forecast;
  selection: Selection;
  caption: string;
  /** One value an hour: the height of the columns. */
  values: Hours;
  /** Colours of the columns, if they have a meaning of their own. */
  colours?: string[];
  /** What is usual, as a line across each column. */
  usual?: (number | undefined)[];
  describe: (hour: number) => string;
}

const TICKS = [4, 10, 16, 22]; // 6 AM, noon, 6 PM and midnight

export function HourBar({ forecast, selection, caption, values, colours, usual = [], describe }: Props) {
  const { now, days, day, hour } = selection;
  const [playing, setPlaying] = useState(false);
  const before = useRef(hour);
  const highest = Math.max(...values, ...usual.map((value) => value ?? 0), 1e-9);

  useEffect(() => {
    if (!playing) return;
    if (hour === 23) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => selectTime({ date: day.date, hour: hour + 1 }), 450);
    return () => clearTimeout(timer);
  }, [playing, hour, day.date]);

  function play() {
    if (!playing && hour === 23) selectTime({ date: day.date, hour: 0 });
    setPlaying(!playing);
  }

  function pick(event: PointerEvent<HTMLDivElement>) {
    if (event.type === 'pointerdown') before.current = hour;
    else if (!event.buttons) return;
    const box = event.currentTarget.getBoundingClientRect();
    const at = Math.floor(((event.clientX - box.left) / box.width) * 24);
    setPlaying(false);
    selectTime({ date: day.date, hour: Math.min(23, Math.max(0, at)) });
  }

  // The finger was only scrolling the page.
  const undo = () => selectTime({ date: day.date, hour: before.current });

  return (
    <section className="time" aria-label="Day and hour">
      <div className="days">
        {days.map(({ date, known }) => (
          <button
            key={date}
            type="button"
            aria-pressed={date === day.date}
            onClick={() => selectTime({ date, hour })}
          >
            <b>{date === now.date ? 'Today' : dateName(date, { weekday: 'short' })}</b>
            <span>{known ? weatherOf(forecast, date) : dateName(date, { month: 'short', day: 'numeric' })}</span>
          </button>
        ))}
      </div>
      <button type="button" className="play" onClick={play} aria-label={playing ? 'Pause' : 'Play the day'}>
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d={playing ? 'M4 3h3v10H4zM9 3h3v10H9z' : 'M4 2.5v11l9-5.5z'} />
        </svg>
      </button>
      <div className="hours">
        <p className="caption">{caption}</p>
        <div className="columns" onPointerDown={pick} onPointerMove={pick} onPointerCancel={undo}>
          {values.map((value, i) => (
            <i
              key={i}
              className={i === hour ? 'chosen' : undefined}
              data-tip={`${hourName(i)}: ${describe(i)}`}
              style={
                {
                  '--height': `${(value / highest) * 100}%`,
                  '--colour': colours?.[i],
                  '--usual': usual[i] === undefined ? undefined : `${(usual[i] / highest) * 100}%`,
                } as CSSProperties
              }
            />
          ))}
        </div>
        <input
          type="range"
          min={0}
          max={23}
          value={hour}
          aria-label="Hour"
          aria-valuetext={`${hourName(hour)} ${dayName(day.date, now.date, hour)}, ${describe(hour)}`}
          onChange={(event) => selectTime({ date: day.date, hour: Number(event.target.value) })}
        />
        <div className="ticks" aria-hidden="true">
          {TICKS.map((tick) => (
            <span key={tick} style={{ left: `${((tick + 0.5) / 24) * 100}%` }}>
              {hourTick(tick)}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

/** "4°" or "-6°, 12 cm": the warmest hour, and the snow of the day if it is worth a word. */
function weatherOf(forecast: Forecast, date: string): string {
  const index = forecast.days.findIndex((day) => day.date === date);
  const warmest = Math.round(Math.max(...(forecast.temperature[index] ?? [0])));
  const snow = Math.round(forecast.conditions.snow[index]?.at(-1) ?? 0); // the last hour looks back on all 24
  return `${warmest}°${snow > 0 ? `, ${snow}\u00a0cm` : ''}`;
}
