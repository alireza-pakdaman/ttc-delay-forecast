import { select } from 'd3-selection';
import { zoom, type ZoomBehavior } from 'd3-zoom';
import { type PointerEvent, type SyntheticEvent, useEffect, useMemo, useRef, useState } from 'react';
import { link, useAddress } from '../address';
import type { Mode, Route, Routes } from '../api';
import { heat, type Measure, missing, type Outlook, show, STEPS, valueOf } from '../forecast';
import outline from '../outline.json';
import { hourName } from '../time';
import { fullName } from './RouteName';

type Point = [x: number, y: number];

const CENTRE = { lon: -79.39, lat: 43.7 };
const KM_PER_DEGREE = { lon: 80.5, lat: 111.1 };
const TILT = (16.7 * Math.PI) / 180; // Toronto's streets are turned this much from north
const ORDER: Mode[] = ['bus', 'streetcar', 'line']; // the last is drawn on top

/** Kilometres from the centre, turned so that the streets run straight across the page. */
function project([lon, lat]: readonly number[]): Point {
  const x = (lon! - CENTRE.lon) * KM_PER_DEGREE.lon;
  const y = (CENTRE.lat - lat!) * KM_PER_DEGREE.lat;
  return [x * Math.cos(TILT) - y * Math.sin(TILT), x * Math.sin(TILT) + y * Math.cos(TILT)];
}

const draw = (points: readonly number[][]) =>
  `M${points.map((point) => project(point).map((v) => v.toFixed(2)).join(' ')).join('L')}`;

type Box = [x: number, y: number, width: number, height: number];

/** The box around some points, with a margin. */
function boxAround(points: Point[], margin: number): Box {
  const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
  const [x, y] = [Math.min(...xs) - margin, Math.min(...ys) - margin];
  return [x, y, Math.max(...xs) + margin - x, Math.max(...ys) + margin - y];
}

const LAND = outline.map((ring) => `${draw(ring)}Z`).join('');
const VAUGHAN = [-79.528, 43.794]; // the subway leaves the city here
const CITY = boxAround([...outline.flat(), VAUGHAN].map(project), 0.8);

interface Props {
  network: Routes;
  outlook: Outlook[];
  measure: Measure;
  hour: number;
}

export function NetworkMap({ network, outlook, measure, hour }: Props) {
  const { params } = useAddress();
  const svg = useRef<SVGSVGElement>(null);
  const layer = useRef<SVGGElement>(null);
  const zoomer = useRef<ZoomBehavior<SVGSVGElement, unknown>>(null);
  const [hovered, setHovered] = useState<{ id: string; x: number; y: number; right: boolean } | null>(null);
  const shapes = useMemo(
    () => new Map(network.routes.map((route) => [route.id, route.paths.map(draw).join('')])),
    [network],
  );

  useEffect(() => {
    const behavior = zoom<SVGSVGElement, unknown>()
      .scaleExtent([1, 8])
      .clickDistance(4) // a hand moves a little during a click
      // Scrolling and one finger move the page. Zoom with a pinch, or with ctrl or cmd held.
      .filter((event) =>
        event.type === 'wheel'
          ? event.ctrlKey || event.metaKey
          : event.type.startsWith('touch')
            ? event.touches.length > 1
            : event.button === 0,
      )
      .on('zoom', ({ transform }) => {
        layer.current?.setAttribute('transform', transform.toString());
        svg.current?.classList.toggle('zoomed', transform.k > 1.01);
      });
    const [x, y, width, height] = CITY;
    behavior.translateExtent([
      [x, y],
      [x + width, y + height],
    ]);
    select(svg.current!).call(behavior);
    zoomer.current = behavior;
  }, []);

  const zoomBy = (times: number) => zoomer.current?.scaleBy(select(svg.current!), times);

  const drawn = outlook
    .map((item) => ({ item, value: valueOf(item, measure) }))
    .sort(
      (a, b) =>
        ORDER.indexOf(a.item.route.mode) - ORDER.indexOf(b.item.route.mode) ||
        (a.value ?? -1) - (b.value ?? -1),
    );
  const found = hovered && outlook.find((item) => item.route.id === hovered.id);

  const routeAt = (event: SyntheticEvent) => (event.target as Element).getAttribute('data-route');

  function onPointerMove(event: PointerEvent<SVGSVGElement>) {
    const id = routeAt(event);
    const box = event.currentTarget.getBoundingClientRect();
    const [x, y] = [event.clientX - box.left, event.clientY - box.top];
    setHovered(id ? { id, x, y, right: x > box.width / 2 } : null);
  }

  // The list has a real link for each route. This is a shortcut for the mouse and for touch.
  function onClick(event: SyntheticEvent) {
    const id = routeAt(event);
    if (id) window.location.hash = link(`route/${id}`, params);
  }

  return (
    <figure className="map">
      <svg
        ref={svg}
        viewBox={CITY.join(' ')}
        role="img"
        aria-label={`Map of the TTC network at ${hourName(hour)}. The list next to it has the same numbers.`}
        onPointerMove={onPointerMove}
        onPointerLeave={() => setHovered(null)}
        onClick={onClick}
      >
        <g ref={layer}>
          <path className="land" d={LAND} />
          {drawn.map(({ item: { route }, value }) => (
            <g key={route.id} className={`route ${route.mode}`}>
              {route.mode === 'line' && <path className="casing" d={shapes.get(route.id)} />}
              <path d={shapes.get(route.id)} style={{ stroke: heat(value, measure) }} />
            </g>
          ))}
          {Object.values(network.stations).map((stops) =>
            stops.map(([name, lon, lat]) => {
              const [x, y] = project([lon, lat]);
              // A dot is a line with round ends. Safari draws it far too large if its length is 0.
              return <path key={`${name}${lon}`} className="station" d={`M${x} ${y}h.001`} />;
            }),
          )}
          {found && (
            <g className={`route hovered ${found.route.mode}`}>
              <path className="casing" d={shapes.get(found.route.id)} />
              <path
                d={shapes.get(found.route.id)}
                style={{ stroke: heat(valueOf(found, measure), measure) }}
              />
            </g>
          )}
          {drawn.map(({ item: { route } }) => (
            <path key={route.id} className="target" data-route={route.id} d={shapes.get(route.id)} />
          ))}
        </g>
      </svg>
      {found && hovered && (
        <div className={`tip${hovered.right ? ' left' : ''}`} style={{ left: hovered.x, top: hovered.y }}>
          {fullName(found.route)}: <strong>{describe(found, measure)}</strong>
        </div>
      )}
      <Scale measure={measure} />
      <div className="zoom">
        <button type="button" aria-label="Zoom in" onClick={() => zoomBy(1.6)}>
          +
        </button>
        <button type="button" aria-label="Zoom out" onClick={() => zoomBy(1 / 1.6)}>
          &minus;
        </button>
      </div>
    </figure>
  );
}

function describe(item: Outlook, measure: Measure): string {
  const value = valueOf(item, measure);
  if (value === undefined) return missing(item);
  return show(value, measure) + (measure === 'trips' ? ' for every 100 trips' : '');
}

/** What the colours mean. */
function Scale({ measure }: { measure: Measure }) {
  return (
    <figcaption className="scale">
      <span>{measure === 'chance' ? 'Chance of a delay, %' : 'Delays for every 100 trips'}</span>
      <div>
        {[0, ...STEPS[measure]].map((step, i) => (
          <i key={step} style={{ background: `var(--heat-${i})` }}>
            {i > 0 && <span>{measure === 'chance' ? step * 100 : step}</span>}
          </i>
        ))}
      </div>
    </figcaption>
  );
}

/** Where one route runs: twice as wide as high, and never closer than a few kilometres. */
export function RouteMap({ network, route }: { network: Routes; route: Route }) {
  const [x, y, width, height] = boxAround(route.paths.flat().map(project), 1.2);
  const size = Math.max(width, height * 2, 12);
  const view = [x + (width - size) / 2, y + (height - size / 2) / 2, size, size / 2];
  return (
    <svg className="route-map" viewBox={view.join(' ')} aria-hidden="true">
      <path className="land" d={LAND} />
      {network.routes
        .filter((other) => other.mode !== 'bus' && other.id !== route.id)
        .map((other) => (
          <path key={other.id} className={`context ${other.mode}`} d={other.paths.map(draw).join('')} />
        ))}
      <path className="chosen" d={route.paths.map(draw).join('')} />
    </svg>
  );
}
