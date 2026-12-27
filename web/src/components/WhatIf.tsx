import type { Factors, WhatIf as Imagined } from '../forecast';
import { selectWhatIf } from '../selection';

const EXAMPLE: Imagined = { snow: 20, temperature: -8 };
const HOTTEST = 38;

interface Props {
  whatIf?: Imagined;
  factors: Factors;
  /** The weather as it is forecast, in words. Missing when there is no forecast for the day. */
  weather?: string;
}

/** The weather of the chosen hour and what it does, with sliders to imagine another. */
export function WhatIf({ whatIf, factors, weather }: Props) {
  return (
    <section className="weather" aria-label="Weather">
      {whatIf || weather ? (
        <p>
          {whatIf ? <b>{`If it is ${whatIf.temperature}° with ${whatIf.snow} cm of new snow:`}</b> : weather}{' '}
          {effect(factors)}
          {!whatIf && (
            <a className="credit" href="https://open-meteo.com/">
              Weather by Open-Meteo.com
            </a>
          )}
        </p>
      ) : (
        <p>No weather forecast for this day, so this is what is usual.</p>
      )}
      {whatIf ? (
        <>
          <Slider
            label="New snow in 24 hours"
            unit=" cm"
            low={0}
            high={25}
            value={whatIf.snow}
            onChange={(snow) => selectWhatIf({ snow, temperature: Math.min(whatIf.temperature, snow ? 0 : HOTTEST) })}
          />
          <Slider
            label="Temperature"
            unit="°"
            low={-25}
            high={HOTTEST}
            value={whatIf.temperature}
            onChange={(temperature) => selectWhatIf({ temperature, snow: temperature > 0 ? 0 : whatIf.snow })}
          />
          <button type="button" onClick={() => selectWhatIf(null)}>
            Back to the forecast
          </button>
        </>
      ) : (
        <button type="button" onClick={() => selectWhatIf(EXAMPLE)}>
          What if it snows?
        </button>
      )}
    </section>
  );
}

interface SliderProps {
  label: string;
  unit: string;
  low: number;
  high: number;
  value: number;
  onChange: (value: number) => void;
}

function Slider({ label, unit, low, high, value, onChange }: SliderProps) {
  return (
    <label className="slider">
      <span>
        {label} <b>{`${value}${unit}`}</b>
      </span>
      <input
        type="range"
        min={low}
        max={high}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

/** "82% more delays than usual on buses, 35% more on streetcars, 42% more on the subway and light rail." */
function effect({ bus, streetcar, line }: Factors): string {
  const change = (times: number) => Math.round((times - 1) * 100);
  const changes = [change(bus), change(streetcar), change(line)];
  if (changes.every((value) => Math.abs(value) < 3)) return 'An ordinary hour for delays.';
  const words = changes.map((value) => (value < 0 ? `${-value}% fewer` : `${value}% more`));
  return `${words[0]} delays than usual on buses, ${words[1]} on streetcars, ${words[2]} on the subway and light rail.`;
}
