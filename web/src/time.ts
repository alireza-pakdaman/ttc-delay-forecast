/**
 * The TTC's day runs from 2 AM to 2 AM. A moment is a service day and an hour of it, counted
 * from 0 at 2 AM, so 22 is midnight and 23 is 1 AM of the next date.
 */
export interface Moment {
  date: string;
  hour: number;
}

const DAY_START = 2;

const parts = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/Toronto',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  hourCycle: 'h23',
});

export function momentOf(time: Date): Moment {
  const part = Object.fromEntries(parts.formatToParts(time).map((p) => [p.type, p.value]));
  const date = `${part.year}-${part.month}-${part.day}`;
  const hour = Number(part.hour) - DAY_START;
  return hour >= 0 ? { date, hour } : { date: addDays(date, -1), hour: hour + 24 };
}

/** 2026-12-27T17, with 24 and 25 for the hours after midnight. */
export function toText({ date, hour }: Moment): string {
  return `${date}T${hour + DAY_START}`;
}

export function fromText(text: string | null): Moment | null {
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{1,2})$/.exec(text ?? '');
  const hour = Number(match?.[2]) - DAY_START;
  return match?.[1] && hour >= 0 && hour < 24 ? { date: match[1], hour } : null;
}

export function hourName(hour: number): string {
  const clock = (hour + DAY_START) % 24;
  if (clock === 0) return 'midnight';
  if (clock === 12) return 'noon';
  return `${clock % 12} ${clock < 12 ? 'AM' : 'PM'}`;
}

/** The same, short enough for the axis of a chart. */
export function hourTick(hour: number): string {
  return hourName(hour).replace('midnight', '12 AM');
}

/** "between 5 and 6 PM" */
export function hourSpan(hour: number): string {
  const [from, to] = [hourName(hour), hourName(hour + 1)];
  const sameHalf = from.slice(-2) === to.slice(-2) && from.includes(' ');
  return `between ${sameHalf ? from.split(' ')[0] : from} and ${to}`;
}

export function addDays(date: string, days: number): string {
  const day = new Date(`${date}T00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
}

export function dateName(date: string, options: Intl.DateTimeFormatOptions): string {
  const day = new Date(`${date}T00:00Z`);
  return day.toLocaleDateString('en-CA', { ...options, timeZone: 'UTC' });
}

/** Midnight and 1 AM belong to the night before. */
export const isLate = (hour: number) => hour >= 24 - DAY_START;

/** "today", "tomorrow" or "Friday". From midnight to 2 AM "tonight", "tomorrow night" or "Friday night". */
export function dayName(date: string, today: string, hour = 0): string {
  if (date === today) return isLate(hour) ? 'tonight' : 'today';
  const day = date === addDays(today, 1) ? 'tomorrow' : dateName(date, { weekday: 'long' });
  return isLate(hour) ? `${day} night` : day;
}
