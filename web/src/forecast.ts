import type { Condition, Day, Forecast, Hours, Mode, Route } from './api';
import { addDays } from './time';

export type Amounts = Record<Condition, number>;

/** The weather of an imagined day. */
export interface WhatIf {
  snow: number; // cm in the last 24 hours
  temperature: number;
}

/** How a route is judged: by the chance of any delay, or by the delays for every 100 trips. */
export type Measure = 'chance' | 'trips';

const DAYS = 7;
const FEW_TRIPS = 4; // with fewer, one delay more or less says nothing
const QUIET: Amounts = { holiday: 0, snow: 0, lying_snow: 0, cold: 0, heat: 0, rain: 0 };

/** How many times more delays than on an ordinary day. */
export function factor(effects: Record<Condition, number>, amounts: Amounts): number {
  const names = Object.keys(effects) as Condition[];
  return Math.exp(names.reduce((sum, name) => sum + effects[name] * amounts[name], 0));
}

/** The chance of a delay when it is usually `usual` and there are `times` as many delays. */
export function chance(usual: number, times: number): number {
  return 1 - (1 - usual) ** times;
}

/**
 * The days to choose from, starting today. If the forecast is too old to cover them, the rest are
 * ordinary days: the page then shows what is usual.
 */
export function coming(forecast: Forecast, today: string): (Day & { known: boolean })[] {
  return Array.from({ length: DAYS }, (_, i) => {
    const date = addDays(today, i);
    const day = forecast.days.find((d) => d.date === date);
    if (day) return { ...day, known: true };
    const weekday = new Date(`${date}T00:00Z`).getUTCDay();
    return { date, kind: weekday === 0 ? 2 : weekday === 6 ? 1 : 0, holiday: null, known: false };
  });
}

/** The conditions in one hour, as forecast or as imagined. */
export function amountsAt(forecast: Forecast, day: Day, hour: number, whatIf?: WhatIf): Amounts {
  const holiday = day.holiday ? 1 : 0;
  if (whatIf) {
    const { snow, temperature } = whatIf;
    const cold = Math.min(15, Math.max(0, -10 - temperature));
    const heat = Math.min(8, Math.max(0, temperature - 30));
    return { ...QUIET, holiday, snow, cold, heat };
  }
  const index = forecast.days.findIndex((d) => d.date === day.date);
  if (index < 0) return { ...QUIET, holiday };
  const of = (name: Exclude<Condition, 'holiday'>) => forecast.conditions[name][index]?.[hour] ?? 0;
  return {
    holiday,
    snow: of('snow'),
    lying_snow: of('lying_snow'),
    cold: of('cold'),
    heat: of('heat'),
    rain: of('rain'),
  };
}

export interface Outlook {
  route: Route;
  /** A trip starts in this hour or started in the hour before. */
  running: boolean;
  /** Missing for a route with too few reports. */
  chance?: number;
  usual?: number;
  /** Delays for every 100 scheduled trips. */
  per100?: number;
  cause?: string;
}

export type Factors = Record<Mode, number>;

export function outlook(forecast: Forecast, route: Route, day: Day, hour: number, times: Factors): Outlook {
  const { usual: usualHours, trips: tripHours, cause } = forecast.routes[route.id] ?? {};
  const trips = tripHours?.[day.kind] ?? [];
  const [now, before] = [trips[hour] ?? 0, trips[hour - 1] ?? 0];
  const running = now + before > 0;
  const usual = usualHours?.[day.kind]?.[hour];
  if (usual === undefined) return { route, running };
  const expected = chance(usual, times[route.mode]);
  // In the last hour of a route few trips start, but those of the hour before are still on the road.
  const busy = Math.max(now, before);
  const per100 = busy >= FEW_TRIPS ? (-Math.log(1 - expected) / busy) * 100 : undefined;
  return { route, running, usual, chance: expected, per100, cause: cause?.toLowerCase() };
}

export function valueOf(item: Outlook, measure: Measure): number | undefined {
  if (!item.running) return undefined;
  return measure === 'chance' ? item.chance : item.per100;
}

/** Why a route has no number at this hour. */
export function missing(item: Outlook): string {
  if (!item.running) return 'not running at this hour';
  return item.chance === undefined ? 'too few reports for a forecast' : 'too few trips at this hour';
}

/** Highest first, without routes that are not running or have no forecast. */
export function rank(items: Outlook[], measure: Measure): Outlook[] {
  return items
    .filter((item) => valueOf(item, measure) !== undefined)
    .sort((a, b) => valueOf(b, measure)! - valueOf(a, measure)!);
}

/** For each hour of a day, about how many routes will have a delay. */
export function routesDelayed(forecast: Forecast, routes: Route[], day: Day, whatIf?: WhatIf): Hours {
  return Array.from({ length: 24 }, (_, hour) => {
    const times = factorsAt(forecast, day, hour, whatIf);
    const items = routes.map((route) => outlook(forecast, route, day, hour, times));
    return items.reduce((sum, item) => sum + (valueOf(item, 'chance') ?? 0), 0);
  });
}

export function factorsAt(forecast: Forecast, day: Day, hour: number, whatIf?: WhatIf): Factors {
  const amounts = amountsAt(forecast, day, hour, whatIf);
  const { line, streetcar, bus } = forecast.effects;
  return { line: factor(line, amounts), streetcar: factor(streetcar, amounts), bus: factor(bus, amounts) };
}

/** Borders between the seven colours of the map. */
export const STEPS: Record<Measure, number[]> = {
  chance: [0.01, 0.02, 0.05, 0.1, 0.2, 0.3],
  trips: [0.1, 0.2, 0.5, 1, 2, 3],
};

export function heat(value: number | undefined, measure: Measure): string {
  if (value === undefined) return 'var(--heat-none)';
  return `var(--heat-${STEPS[measure].filter((step) => value >= step).length})`;
}

export function percent(share: number): string {
  const value = share * 100;
  return `${value < 10 && value > 0 ? value.toFixed(1) : Math.round(value)}%`;
}

export function show(value: number, measure: Measure): string {
  return measure === 'chance' ? percent(value) : value.toFixed(1);
}
