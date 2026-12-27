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

const PAUSE = 200; // ms between writes. Browsers block a page that writes its address on every step of a drag.

const read = () => window.location.hash.replace(/^#\/?/, '');

let shown = read();
let written = -PAUSE;
let waiting = 0;
const listeners = new Set<() => void>();

function show(address: string): void {
  shown = address;
  for (const listener of listeners) listener();
}

function write(address: string): void {
  window.clearTimeout(waiting);
  const wait = written + PAUSE - performance.now();
  if (wait > 0) {
    waiting = window.setTimeout(() => write(address), wait);
    return;
  }
  written = performance.now();
  window.history.replaceState(window.history.state, '', address);
}

// A link, the back button or an address typed by hand
window.addEventListener('hashchange', () => {
  window.clearTimeout(waiting);
  show(read());
});

function subscribe(changed: () => void): () => void {
  listeners.add(changed);
  return () => listeners.delete(changed);
}

export function useAddress(): Address {
  const [path = '', query] = useSyncExternalStore(subscribe, () => shown).split('?');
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
  const [path = '', query] = shown.split('?');
  const params = new URLSearchParams(query);
  for (const [name, value] of Object.entries(changes)) {
    if (value === null) params.delete(name);
    else params.set(name, value);
  }
  const address = link(path, params);
  show(address.slice(2));
  write(address);
}
