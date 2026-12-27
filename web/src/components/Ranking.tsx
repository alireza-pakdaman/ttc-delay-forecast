import { type CSSProperties, useState } from 'react';
import { link, setParams, useAddress } from '../address';
import type { Mode } from '../api';
import { heat, type Measure, type Outlook, percent, rank, show, STEPS, valueOf } from '../forecast';
import { Badge, fullName } from './RouteName';

const GROUPS: { mode: Mode; title: string; first: number }[] = [
  { mode: 'line', title: 'Subway and light rail', first: 5 },
  { mode: 'streetcar', title: 'Streetcars', first: 5 },
  { mode: 'bus', title: 'Buses', first: 8 },
];

/** Every route, the most likely to be delayed first. */
export function Ranking({ outlook, measure }: { outlook: Outlook[]; measure: Measure }) {
  const [search, setSearch] = useState('');
  const wanted = search.trim().toLowerCase();
  const matches = outlook.filter(({ route }) => fullName(route).toLowerCase().includes(wanted));
  return (
    <div className="ranking">
      <div className="controls">
        <input
          type="search"
          placeholder="Find your route"
          aria-label="Find your route"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <div className="switch" role="group" aria-label="Rank by">
          <button type="button" aria-pressed={measure === 'chance'} onClick={() => setParams({ by: null })}>
            Chance
          </button>
          <button type="button" aria-pressed={measure === 'trips'} onClick={() => setParams({ by: 'trips' })}>
            Per 100 trips
          </button>
        </div>
      </div>
      {GROUPS.map(({ mode, title, first }) => {
        const items = matches.filter((item) => item.route.mode === mode);
        return <Group key={mode} title={title} first={wanted ? 20 : first} items={items} measure={measure} />;
      })}
      {matches.length === 0 && <p className="none">No route with that number or name.</p>}
    </div>
  );
}

function Group({ title, first, items, measure }: { title: string; first: number; items: Outlook[]; measure: Measure }) {
  const { params } = useAddress();
  const [open, setOpen] = useState(false);
  if (items.length === 0) return null;
  const ranked = rank(items, measure);
  const shown = open ? ranked : ranked.slice(0, first);
  const idle = items.length - ranked.length;
  const longest = STEPS[measure].at(-1)! * 1.25;
  return (
    <section>
      <h2>{title}</h2>
      <ol>
        {shown.map((item) => {
          const value = valueOf(item, measure)!;
          const different = measure === 'chance' && Math.abs(item.chance! - item.usual!) >= 0.01;
          return (
            <li key={item.route.id}>
              <a href={link(`route/${item.route.id}`, params)}>
                <Badge route={item.route} />
                <span className="name">{item.route.name}</span>
                {different && <span className="usual">usually {percent(item.usual!)}</span>}
                <b>{show(value, measure)}</b>
                <i
                  style={
                    {
                      '--length': `${Math.min(1, value / longest) * 100}%`,
                      '--colour': heat(value, measure),
                    } as CSSProperties
                  }
                />
              </a>
            </li>
          );
        })}
      </ol>
      {ranked.length === 0 && <p className="none">Nothing is running at this hour.</p>}
      {ranked.length > first && (
        <button type="button" className="more" onClick={() => setOpen(!open)}>
          {open ? 'Show fewer' : `Show all ${ranked.length}`}
        </button>
      )}
      {(open || ranked.length <= first) && idle > 0 && ranked.length > 0 && (
        <p className="none">{idle} more not running at this hour.</p>
      )}
    </section>
  );
}
