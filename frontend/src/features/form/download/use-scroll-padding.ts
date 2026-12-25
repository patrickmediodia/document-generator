/*
 * Keeps what takes focus clear of a bar that sticks to the bottom of the
 * window.
 */
import {useEffect} from 'react';
import type {RefObject} from 'react';

export function useScrollPadding(barRef: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    if (!barRef.current) {
      return undefined;
    }
    const bar: HTMLElement = barRef.current;
    const root = document.documentElement;

    function update() {
      // In a low window the bar follows the form and covers nothing.
      const covers = getComputedStyle(bar).position === 'sticky';
      root.style.scrollPaddingBottom = covers ? `${bar.offsetHeight}px` : '';
    }

    const observer = new ResizeObserver(update);
    observer.observe(bar);
    window.addEventListener('resize', update);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', update);
      root.style.scrollPaddingBottom = '';
    };
  }, [barRef]);
}
