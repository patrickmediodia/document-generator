/*
 * Asks for the list again when the tab is shown again, so that it has what
 * others did meanwhile.
 */
import {useEffect, useEffectEvent, useRef} from 'react';
import type {RefObject} from 'react';

/** Focus goes to the heading if the card that had it has gone. */
export function useRefreshOnReturn(
  refresh: () => void,
  templates: readonly unknown[],
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  const focusedRef = useRef<Element>(null);

  const askAgain = useEffectEvent(() => {
    if (document.visibilityState === 'visible') {
      focusedRef.current = document.activeElement;
      refresh();
    }
  });

  useEffect(() => {
    function follow() {
      askAgain();
    }

    document.addEventListener('visibilitychange', follow);
    return () => document.removeEventListener('visibilitychange', follow);
  }, []);

  useEffect(() => {
    const isGone = focusedRef.current?.isConnected === false;
    if (isGone && document.activeElement === document.body) {
      focusedRef.current = null;
      headingRef.current?.focus();
    }
  }, [templates, headingRef]);
}
