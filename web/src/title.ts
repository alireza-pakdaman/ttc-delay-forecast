import { useEffect } from 'react';

const SITE = 'TTC Delay Forecast';

/** The name of the page in the tab and in the browser's history. */
export function useTitle(name?: string): void {
  useEffect(() => {
    document.title = name ? `${name} | ${SITE}` : SITE;
  }, [name]);
}
