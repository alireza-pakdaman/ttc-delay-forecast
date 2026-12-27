import { useEffect, useState } from 'react';
import { setParams, useAddress } from './address';
import type { Day, Forecast } from './api';
import { coming, type Measure, type WhatIf } from './forecast';
import { fromText, type Moment, momentOf, toText } from './time';

export interface Selection {
  now: Moment;
  days: (Day & { known: boolean })[];
  day: Day & { known: boolean };
  hour: number;
  measure: Measure;
  whatIf?: WhatIf;
}

function useNow(): Moment {
  const [time, setTime] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return momentOf(time);
}

const within = (text: string | null, low: number, high: number) =>
  Math.min(high, Math.max(low, Number(text) || 0));

/** The day, hour, measure and imagined weather in the address. Without a time, it is now. */
export function useSelection(forecast: Forecast): Selection {
  const { params } = useAddress();
  const now = useNow();
  const days = coming(forecast, now.date);
  const asked = fromText(params.get('t'));
  const day = days.find((d) => d.date === asked?.date);
  return {
    now,
    days,
    day: day ?? days[0]!,
    hour: day && asked ? asked.hour : now.hour,
    measure: params.get('by') === 'trips' ? 'trips' : 'chance',
    whatIf: params.has('snow')
      ? { snow: within(params.get('snow'), 0, 25), temperature: within(params.get('temp'), -25, 38) }
      : undefined,
  };
}

export function selectTime(moment: Moment): void {
  setParams({ t: toText(moment) });
}

export function selectWhatIf(whatIf: WhatIf | null): void {
  setParams({
    snow: whatIf && String(whatIf.snow),
    temp: whatIf && String(whatIf.temperature),
  });
}
