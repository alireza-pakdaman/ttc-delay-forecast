import { useSyncExternalStore } from 'react';

/**
 * Everything the page shows is in its address, after the #, so any view can be linked to:
 * #/route/bus-52?t=2026-12-27T17&snow=20
 */
export interface Address {
  page: string;
  id: string;
  params: URLSearchParams;
}

const read = () => window.location.hash.replace(/^#\/?/, '');

function subscribe(changed: () => void): () => void {
  window.addEventListener('hashchange', changed);
  return () => window.removeEventListener('hashchange', changed);
}

export function useAddress(): Address {
  const [path = '', query] = useSyncExternalStore(subscribe, read).split('?');
  const [page = '', id = ''] = path.split('/');
  return { page, id, params: new URLSearchParams(query) };
}

/** A link to another page that keeps the chosen time. */
export function link(path: string, params: URLSearchParams): string {
  const query = params.toString();
  return `#/${path}${query && `?${query}`}`;
}

/** Change parameters without adding a step to the browser's history. null removes one. */
export function setParams(changes: Record<string, string | null>): void {
  const [path = '', query] = read().split('?');
  const params = new URLSearchParams(query);
  for (const [name, value] of Object.entries(changes)) {
    if (value === null) params.delete(name);
    else params.set(name, value);
  }
  window.history.replaceState(null, '', link(path, params));
  window.dispatchEvent(new HashChangeEvent('hashchange'));
}
