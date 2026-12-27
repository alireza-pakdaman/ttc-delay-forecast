import type { Route } from '../api';

/** "Line 1 Yonge-University" or "52 Lawrence West" */
export function fullName({ mode, number, name }: Route): string {
  return `${mode === 'line' ? 'Line ' : ''}${number} ${name}`;
}

export function Badge({ route }: { route: Route }) {
  return <span className={`badge ${route.mode}`}>{route.number}</span>;
}
