import type { Forecast, Routes } from '../api';
import { useApi } from '../api';
import { HourBar } from '../components/HourBar';
import { NetworkMap } from '../components/NetworkMap';
import { Ranking } from '../components/Ranking';
import { fullName } from '../components/RouteName';
import { WhatIf } from '../components/WhatIf';
import { factorsAt, outlook, percent, rank, routesDelayed, show } from '../forecast';
import { type Selection, useSelection } from '../selection';
import { dayName, hourName, hourSpan } from '../time';
import { useTitle } from '../title';

/** The whole network at one hour. */
export function Now() {
  const forecast = useApi<Forecast>('forecast');
  const network = useApi<Routes>('routes');
  const selection = useSelection(forecast);
  const { day, hour, measure, whatIf } = selection;
  const factors = factorsAt(forecast, day, hour, whatIf);
  const items = network.routes.map((route) => outlook(forecast, route, day, hour, factors));
  const [first, second] = rank(items, measure);
  const delayed = routesDelayed(forecast, network.routes, day, whatIf);
  useTitle();

  return (
    <>
      <header className="headline">
        <p className="when">{when(selection)}</p>
        {first && (
          <h1>
            {fullName(first.route)}{' '}
            {measure === 'chance' ? 'is the most likely to be delayed' : 'has the most delays per trip'}
          </h1>
        )}
        {first && measure === 'chance' && (
          <p>
            The chance of a delay of five minutes or more somewhere on the route is <b>{percent(first.chance!)}</b>{' '}
            {hourSpan(hour)}.{first.cause && ` The most common reason is ${first.cause}.`}
            {second && ` Next is ${fullName(second.route)} with ${percent(second.chance!)}.`}
          </p>
        )}
        {first && measure === 'trips' && (
          <p>
            Expect <b>{show(first.per100!, measure)}</b> delays of five minutes or more for every 100 trips{' '}
            {hourSpan(hour)}.{second && ` Next is ${fullName(second.route)} with ${show(second.per100!, measure)}.`}
          </p>
        )}
        <p className="about">
          An unofficial forecast for the TTC, Toronto's public transit, made from past delays, the schedule and the weather.
          It does not know what is happening right now.
        </p>
      </header>
      <HourBar
        caption="Routes with a delay, hour by hour"
        forecast={forecast}
        selection={selection}
        values={delayed}
        describe={(at) => {
          const count = Math.round(delayed[at]!);
          return `about ${count} ${count === 1 ? 'route' : 'routes'} with a delay`;
        }}
      />
      <WhatIf whatIf={whatIf} factors={factors} weather={weatherAt(forecast, selection)} />
      <div className="network">
        <NetworkMap network={network} outlook={items} measure={measure} hour={hour} />
        <Ranking outlook={items} measure={measure} />
      </div>
    </>
  );
}

/** "This hour, 5 PM", "Friday, New Year's Day, at noon" or "Tomorrow at 5 PM, if it snowed 20 cm" */
export function when({ now, day, hour, whatIf }: Selection): string {
  let imagined = '';
  if (whatIf) imagined = whatIf.snow ? `, if it snowed ${whatIf.snow} cm` : `, if it were ${whatIf.temperature}°`;
  if (day.date === now.date && hour === now.hour) return `This hour, ${hourName(hour)}${imagined}`;
  const name = dayName(day.date, now.date, hour);
  const holiday = day.holiday && !name.endsWith('night') ? `, ${day.holiday},` : '';
  return `${name[0]!.toUpperCase()}${name.slice(1)}${holiday} at ${hourName(hour)}${imagined}`;
}

/** The weather in words, if there is a forecast for this day. */
export function weatherAt(forecast: Forecast, { day, hour }: Selection): string | undefined {
  const index = forecast.days.findIndex((d) => d.date === day.date);
  if (index < 0) return undefined;
  const { snow, lying_snow: lying, rain } = forecast.conditions;
  const degrees = `${Math.round(forecast.temperature[index]![hour]!)}°`;
  const fresh = Math.round(snow[index]![hour]!);
  if (fresh >= 1) return `${degrees} and ${fresh} cm of snow in the last 24 hours.`;
  if (lying[index]![hour]! >= 3) return `${degrees} with snow still on the ground.`;
  if (rain[index]![hour]! >= 1) return `${degrees} and rain.`;
  return `${degrees}, no rain or snow.`;
}
