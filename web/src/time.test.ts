import { expect, test } from 'vitest';
import { dayName, fromText, hourName, hourSpan, momentOf, toText } from './time';

test('until 2 AM it is still the day before', () => {
  expect(momentOf(new Date('2026-12-27T06:59:00Z'))).toEqual({ date: '2026-12-26', hour: 23 });
  expect(momentOf(new Date('2026-12-27T07:00:00Z'))).toEqual({ date: '2026-12-27', hour: 0 });
});

test('it is Toronto time, in winter and in summer', () => {
  expect(momentOf(new Date('2026-12-27T22:30:00Z'))).toEqual({ date: '2026-12-27', hour: 15 });
  expect(momentOf(new Date('2026-07-01T21:30:00Z'))).toEqual({ date: '2026-07-01', hour: 15 });
});

test('it follows the clock on the wall in the nights when the clocks change', () => {
  expect(momentOf(new Date('2027-03-14T06:59:00Z'))).toEqual({ date: '2027-03-13', hour: 23 });
  expect(momentOf(new Date('2027-03-14T07:10:00Z'))).toEqual({ date: '2027-03-14', hour: 1 }); // 3:10 AM
  expect(momentOf(new Date('2027-11-07T05:30:00Z'))).toEqual({ date: '2027-11-06', hour: 23 }); // 1:30 AM
  expect(momentOf(new Date('2027-11-07T06:30:00Z'))).toEqual({ date: '2027-11-06', hour: 23 }); // and again
  expect(momentOf(new Date('2027-11-07T07:10:00Z'))).toEqual({ date: '2027-11-07', hour: 0 });
});

test('a moment survives the trip through the address bar', () => {
  expect(toText({ date: '2026-12-27', hour: 22 })).toBe('2026-12-27T24');
  expect(fromText('2026-12-27T24')).toEqual({ date: '2026-12-27', hour: 22 });
  expect(fromText('2026-12-27T26')).toBeNull();
  expect(fromText('soon')).toBeNull();
  expect(fromText(null)).toBeNull();
});

test('hours have names', () => {
  expect([0, 9, 10, 11, 21, 22, 23].map(hourName)).toEqual([
    '2 AM',
    '11 AM',
    'noon',
    '1 PM',
    '11 PM',
    'midnight',
    '1 AM',
  ]);
  expect(hourSpan(15)).toBe('between 5 and 6 PM');
  expect(hourSpan(9)).toBe('between 11 AM and noon');
  expect(hourSpan(10)).toBe('between noon and 1 PM');
  expect(hourSpan(23)).toBe('between 1 and 2 AM');
});

test('days have names', () => {
  expect(dayName('2026-12-31', '2026-12-31')).toBe('today');
  expect(dayName('2027-01-01', '2026-12-31')).toBe('tomorrow');
  expect(dayName('2027-01-02', '2026-12-31')).toBe('Saturday');
  // 1 AM on January 2 belongs to the night of the 1st.
  expect([21, 23].map((hour) => dayName('2027-01-01', '2026-12-27', hour))).toEqual(['Friday', 'Friday night']);
  expect(dayName('2026-12-31', '2026-12-31', 22)).toBe('tonight');
});
