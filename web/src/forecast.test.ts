import { expect, test } from 'vitest';
import example from '../../tests/example.json';
import type { Forecast, Route } from './api';
import {
  amountsAt,
  chance,
  coming,
  factor,
  factorsAt,
  heat,
  missing,
  outlook,
  percent,
  rank,
  routesDelayed,
} from './forecast';

const hours = (value: number) => Array<number>(24).fill(value);
const effects = { holiday: 0, snow: 0.03, lying_snow: 0, cold: 0.02, heat: 0.1, rain: 0 };
const forecast: Forecast = {
  updated: '2026-12-27T10:00-05:00',
  data_until: '2026-11-30',
  days: [
    { date: '2026-12-31', kind: 0, holiday: null },
    { date: '2027-01-01', kind: 2, holiday: "New Year's Day" },
  ],
  temperature: [hours(-5), hours(-5)],
  conditions: {
    snow: [hours(0), hours(10)],
    lying_snow: [hours(0), hours(0)],
    cold: [hours(0), hours(0)],
    heat: [hours(0), hours(0)],
    rain: [hours(0), hours(0)],
  },
  effects: { line: effects, streetcar: effects, bus: effects },
  routes: {
    'bus-52': { usual: [hours(0.1), hours(0.1), hours(0.05)], trips: [hours(20), hours(20), hours(10)], cause: 'Weather' },
    'bus-9': { usual: [hours(0.05), hours(0.05), hours(0.05)], trips: [hours(4), hours(0), hours(0)], cause: null },
    'bus-8': { usual: null, trips: [hours(2), hours(2), hours(2)], cause: null },
  },
};
const route = (number: string): Route => ({ id: `bus-${number}`, mode: 'bus', number, name: '', paths: [] });
const [weekday, holiday] = [forecast.days[0]!, forecast.days[1]!];

test('the example shared with the Python tests', () => {
  const times = factor(example.effects, example.amounts);
  expect(times).toBeCloseTo(example.factor, 4);
  expect(chance(example.usual, times)).toBeCloseTo(example.chance, 4);
});

test('an ordinary hour has the usual chance, snow raises it', () => {
  const quiet = outlook(forecast, route('52'), weekday, 15, factorsAt(forecast, weekday, 15));
  expect(quiet.chance).toBeCloseTo(0.1);
  expect(quiet.cause).toBe('weather');
  const snowy = factorsAt(forecast, weekday, 15, { snow: 20, temperature: -5 });
  expect(outlook(forecast, route('52'), weekday, 15, snowy).chance).toBeCloseTo(0.1747, 4);
});

test('a holiday uses the Sunday numbers and its own weather', () => {
  expect(amountsAt(forecast, holiday, 3)).toMatchObject({ holiday: 1, snow: 10 });
  const item = outlook(forecast, route('52'), holiday, 3, factorsAt(forecast, holiday, 3));
  expect(item.usual).toBe(0.05);
  expect(item.chance).toBeCloseTo(chance(0.05, Math.exp(0.3)));
});

test('what if: only what goes beyond -10 and 30 degrees counts', () => {
  expect(amountsAt(forecast, weekday, 0, { snow: 5, temperature: -9 })).toMatchObject({ snow: 5, cold: 0 });
  expect(amountsAt(forecast, weekday, 0, { snow: 0, temperature: -22 })).toMatchObject({ cold: 12, heat: 0 });
  expect(amountsAt(forecast, weekday, 0, { snow: 0, temperature: 50 })).toMatchObject({ cold: 0, heat: 8 });
});

test('the ranking leaves out routes without a forecast and routes that do not run', () => {
  const times = factorsAt(forecast, weekday, 15);
  const at = (day = weekday) => ['8', '9', '52'].map((n) => outlook(forecast, route(n), day, 15, times));
  expect(rank(at(), 'chance').map((item) => item.route.number)).toEqual(['52', '9']);
  // For every trip, the small route has more delays.
  expect(rank(at(), 'trips').map((item) => item.route.number)).toEqual(['9', '52']);
  expect(rank(at(holiday), 'chance').map((item) => item.route.number)).toEqual(['52']);
  expect(at(holiday).slice(0, 2).map(missing)).toEqual(['too few reports for a forecast', 'not running at this hour']);
});

test('delays per trip count the trips that are on the road', () => {
  const trips = [...hours(12)];
  trips[23] = 1; // the last one of the day
  const late = { ...forecast, routes: { 'bus-52': { ...forecast.routes['bus-52']!, trips: [trips, trips, trips] } } };
  const at = (hour: number) => outlook(late, route('52'), weekday, hour, factorsAt(late, weekday, hour)).per100;
  expect(at(23)).toBeCloseTo(at(22)!);
  expect(outlook(forecast, route('9'), weekday, 0, factorsAt(forecast, weekday, 0)).per100).toBeCloseTo(1.28, 2);
});

test('only routes that are running count as delayed', () => {
  const routes = ['52', '9', '8'].map(route);
  expect(routesDelayed(forecast, routes, weekday)[15]).toBeCloseTo(0.15);
  expect(routesDelayed(forecast, routes, holiday, { snow: 0, temperature: 0 })[15]).toBeCloseTo(0.05);
});

test('after the forecast has run out, the days are ordinary ones', () => {
  const days = coming(forecast, '2027-01-01');
  expect(days.map((day) => day.known)).toEqual([true, false, false, false, false, false, false]);
  expect(days.map((day) => day.kind)).toEqual([2, 1, 2, 0, 0, 0, 0]);
  expect(factorsAt(forecast, days[1]!, 5).bus).toBe(1);
});

test('colours and numbers', () => {
  expect([undefined, 0, 0.05, 0.9].map((v) => heat(v, 'chance'))).toEqual([
    'var(--heat-none)',
    'var(--heat-0)',
    'var(--heat-3)',
    'var(--heat-6)',
  ]);
  expect([0, 0.004, 0.0951, 0.1, 0.284].map(percent)).toEqual(['0%', '0.4%', '9.5%', '10%', '28%']);
});
