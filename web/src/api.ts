import { use } from 'react';

export type Mode = 'line' | 'streetcar' | 'bus';
export type Condition = 'holiday' | 'snow' | 'lying_snow' | 'cold' | 'heat' | 'rain';

/** 24 values, one for each hour of a service day, starting at 2 AM. */
export type Hours = number[];

export interface Route {
  id: string;
  mode: Mode;
  number: string;
  name: string;
  paths: [lon: number, lat: number][][];
}

export interface Routes {
  routes: Route[];
  stations: Record<string, [name: string, lon: number, lat: number][]>;
}

export interface Day {
  date: string;
  kind: 0 | 1 | 2; // weekday, Saturday, Sunday or holiday
  holiday: string | null;
}

export interface RouteForecast {
  usual: Hours[] | null; // the normal chance, one list a kind of day. Missing for a new route.
  trips: Hours[];
  cause: string | null; // the most common one in the last twelve months
}

export interface Forecast {
  updated: string;
  data_until: string;
  days: Day[];
  temperature: Hours[]; // one list a day
  conditions: Record<Exclude<Condition, 'holiday'>, Hours[]>;
  effects: Record<Mode, Record<Condition, number>>;
  routes: Record<string, RouteForecast>;
}

export interface Cause {
  cause: string;
  delays: number;
}

/** One route over the last twelve months in the files. */
export interface RouteRecord {
  week: Hours[]; // delays from Monday to Sunday
  causes: (Cause & { typical: number })[];
  places: { place: string; delays: number }[];
  months: number[]; // since January 2014
}

export interface History {
  reports: number;
  months: Record<Mode, number[]>;
  week: Hours[];
  causes: (Cause & { mode: Mode })[];
  routes: { id: string; delays: number; typical: number; cause: string | null }[];
}

type Compared = 'happened' | 'forecast' | 'average';

export interface Accuracy {
  from: string;
  to: string;
  snow: number[]; // cm, one value a day
  snow_day: number;
  modes: Record<
    Mode,
    {
      routes: number;
      top: number;
      picks: { forecast: number; average: number; random: number };
      picks_gain: [number, number];
      log_loss: { forecast: number; average: number };
      calibration: { said: number; happened: number; hours: number }[];
      daily: Record<Compared, number[]>;
    }
  >;
}

const answers = new Map<string, Promise<unknown>>();

/** The answer of the API. The component waits in the nearest <Suspense> until it is there. */
export function useApi<T>(path: string): T {
  let answer = answers.get(path);
  if (!answer) {
    answer = fetch(`${import.meta.env.BASE_URL}api/${path}.json`).then((response) => {
      if (!response.ok) throw new Error(`${path}: ${response.status}`);
      return response.json();
    });
    answers.set(path, answer);
  }
  return use(answer as Promise<T>);
}
