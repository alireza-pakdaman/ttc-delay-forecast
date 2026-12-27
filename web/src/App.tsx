import { Component, type ReactNode, Suspense } from 'react';
import { link, useAddress } from './address';
import type { Forecast } from './api';
import { useApi } from './api';
import { Tip } from './components/Tip';
import { AccuracyPage } from './pages/AccuracyPage';
import { HistoryPage } from './pages/HistoryPage';
import { Now } from './pages/Now';
import { RoutePage } from './pages/RoutePage';
import { useScroll } from './scroll';
import { addDays, dateName, momentOf } from './time';

const PAGES = [
  { page: '', name: 'Forecast' },
  { page: 'history', name: 'History' },
  { page: 'accuracy', name: 'How good is it?' },
];

export function App() {
  const { page, id, params } = useAddress();
  useScroll(`${page}/${id}`);

  return (
    <>
      <header className="site">
        <a className="brand" href={link('', params)}>
          <img src="./favicon.svg" alt="" width="28" height="28" />
          TTC Delay Forecast
        </a>
        <nav>
          {PAGES.map((item) => (
            <a key={item.page} href={link(item.page, params)} aria-current={item.page === page ? 'page' : undefined}>
              {item.name}
            </a>
          ))}
        </nav>
        <ThemeButton />
      </header>
      <main>
        <ErrorBoundary key={page + id}>
          <Suspense fallback={<p className="loading">Loading</p>}>
            {page === 'route' ? (
              <RoutePage id={id} />
            ) : page === 'history' ? (
              <HistoryPage />
            ) : page === 'accuracy' ? (
              <AccuracyPage />
            ) : (
              <Now />
            )}
          </Suspense>
        </ErrorBoundary>
      </main>
      <footer>
        <ErrorBoundary quiet>
          <Suspense>
            <Freshness />
          </Suspense>
        </ErrorBoundary>
        <p>
          Made by <a href="https://alirezapakdaman.com">Alireza Pakdaman</a>.{' '}
          <a href="https://github.com/alireza-pakdaman/ttc-delay-forecast">Source on GitHub</a>. Unofficial, not
          affiliated with the TTC.
        </p>
        <p>
          Contains information licensed under the{' '}
          <a href="https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/">
            Open Government Licence – Toronto
          </a>
          . Weather data by <a href="https://open-meteo.com/">Open-Meteo.com</a>,{' '}
          <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. The snow in cm is calculated from it.
        </p>
      </footer>
      <Tip />
    </>
  );
}

/** Says when the forecast was made, and warns when it has run out. */
function Freshness() {
  const { updated, data_until: until, days } = useApi<Forecast>('forecast');
  const made = new Date(updated).toLocaleString('en-CA', {
    timeZone: 'America/Toronto',
    dateStyle: 'medium',
    timeStyle: 'short',
  });
  const last = days.at(-1)!.date;
  return (
    <p>
      Forecast made {made}, from reports until {dateName(until, { dateStyle: 'medium' })}.
      {last < momentOf(new Date()).date && (
        <strong>
          {' '}
          It ran out on {dateName(addDays(last, 1), { dateStyle: 'medium' })}, so the page shows what is usual instead.
        </strong>
      )}
    </p>
  );
}

function ThemeButton() {
  function toggle() {
    const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem('theme', theme);
    } catch {
      // Storage is blocked. The choice lasts until the page is closed.
    }
  }
  return (
    <button type="button" className="theme" onClick={toggle} aria-label="Switch between light and dark">
      <svg viewBox="0 0 16 16" aria-hidden="true">
        <path d="M8 1.5a6.5 6.5 0 1 0 0 13zM8 1.5a6.5 6.5 0 1 1 0 13" />
      </svg>
    </button>
  );
}

interface BoundaryProps {
  children: ReactNode;
  quiet?: boolean;
}

class ErrorBoundary extends Component<BoundaryProps, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    if (!this.state.failed) return this.props.children;
    if (this.props.quiet) return null;
    return (
      <p className="none">
        This page could not be loaded.{' '}
        <button type="button" onClick={() => window.location.reload()}>
          Try again
        </button>
      </p>
    );
  }
}
