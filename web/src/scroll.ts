import { useEffect } from 'react';

const left = new Map<number, number>(); // how far down each page in the browser's history was left
let here = 0;

// The browser would go back to the old position too early, while the other page is still shown.
window.history.scrollRestoration = 'manual';
window.addEventListener('popstate', () => left.set(here, window.scrollY));

/** A new page starts at the top. The way back leads to where the page was left. */
export function useScroll(page: string): void {
  useEffect(() => {
    here = window.history.state?.id ?? Date.now();
    window.history.replaceState({ id: here }, '');
    window.scrollTo(0, left.get(here) ?? 0);
  }, [page]);
}
