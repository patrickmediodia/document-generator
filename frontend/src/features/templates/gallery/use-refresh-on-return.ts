/*
 * Asks for the list again when the tab is shown again, so that it has what
 * others did meanwhile.
 */
import {useEffect, useEffectEvent, useRef} from 'react';
import type {RefObject} from 'react';

interface RefreshableList {
  /** A new object each time an answer has been handled. */
  list: object;
  refresh: () => void;
}

/**
 * Nothing is asked for and focus stays put while something is open over the
 * gallery. Otherwise focus goes to the heading if the card that had it has gone.
 */
export function useRefreshOnReturn(
  {list, refresh}: RefreshableList,
  isCovered: boolean,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  const focusedRef = useRef<Element>(null);

  const askAgain = useEffectEvent(() => {
    if (document.visibilityState === 'visible' && !isCovered) {
      focusedRef.current = document.activeElement;
      refresh();
    }
  });

  const keepFocus = useEffectEvent(() => {
    const isGone = focusedRef.current?.isConnected === false;
    focusedRef.current = null;
    if (!isCovered && isGone && document.activeElement === document.body) {
      headingRef.current?.focus();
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
    keepFocus();
  }, [list]);
}
