import { useEffect, useState } from 'react';

/** Shows the data-tip text of whatever the pointer is on. One for the whole page. */
export function Tip() {
  const [tip, setTip] = useState<{ text: string; x: number; y: number } | null>(null);

  useEffect(() => {
    function move(event: globalThis.PointerEvent) {
      const text = (event.target as Element | null)?.closest?.('[data-tip]')?.getAttribute('data-tip');
      setTip(text ? { text, x: event.clientX, y: event.clientY } : null);
    }
    const hide = () => setTip(null);
    document.addEventListener('pointermove', move);
    document.addEventListener('pointerdown', move);
    document.addEventListener('scroll', hide, { passive: true });
    return () => {
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerdown', move);
      document.removeEventListener('scroll', hide);
    };
  }, []);

  if (!tip) return null;
  const right = tip.x > window.innerWidth / 2;
  return (
    <div className={`tip floating${right ? ' left' : ''}`} style={{ left: tip.x, top: tip.y }} aria-hidden="true">
      {tip.text}
    </div>
  );
}
