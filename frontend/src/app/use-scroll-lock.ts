/* Keeps the page behind the drawer from scrolling. */
import {useEffect} from 'react';

/**
 * Fluent locks the page only if it scrolls as the drawer opens. This locks it
 * also when it grows later, as a gallery that is still loading does.
 */
export function useScrollLock(isLocked: boolean): void {
  useEffect(() => {
    if (!isLocked) {
      return undefined;
    }
    const root = document.documentElement;
    const observer = new ResizeObserver(() => {
      const {height} = document.body.getBoundingClientRect();
      if (Math.floor(height) > window.innerHeight) {
        root.style.overflowY = 'hidden';
        // The scroll bar's place stays, so nothing moves sideways.
        root.style.scrollbarGutter = 'stable';
      }
    });
    observer.observe(document.body);
    return () => {
      observer.disconnect();
      root.style.overflowY = '';
      root.style.scrollbarGutter = '';
    };
  }, [isLocked]);
}
