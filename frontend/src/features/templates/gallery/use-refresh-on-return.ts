/*
 * Asks for the list again when the tab is shown again, so that it has what
 * others did meanwhile, and keeps focus on the page when an answer to any
 * request for the list takes away what had it.
 */
import {useEffect, useEffectEvent, useRef} from 'react';
import type {RefObject} from 'react';

interface RefreshableList {
  /** How many requests for the list have been answered. */
  answers: number;
  refresh: () => void;
}

/**
 * Nothing is asked for and focus stays put while something is open over the
 * page. Otherwise focus goes to the heading if what had it has gone.
 */
export function useRefreshOnReturn(
  {answers, refresh}: RefreshableList,
  isCovered: boolean,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  /** What last had focus in the page, leaving out what is open over it. */
  const focusedRef = useRef<Element>(null);

  const askAgain = useEffectEvent(() => {
    if (document.visibilityState === 'visible' && !isCovered) {
      refresh();
    }
  });

  const note = useEffectEvent(({target}: FocusEvent) => {
    const page = headingRef.current?.closest('main');
    if (target instanceof Element && page?.contains(target) === true) {
      focusedRef.current = target;
    }
  });

  const keepFocus = useEffectEvent(() => {
    const isGone = focusedRef.current?.isConnected === false;
    if (!isCovered && isGone && document.activeElement === document.body) {
      // The message about what happened may be in view, and stays there.
      headingRef.current?.focus({preventScroll: true});
    }
  });

  useEffect(() => {
    function follow() {
      askAgain();
    }
    function remember(event: FocusEvent) {
      note(event);
    }

    document.addEventListener('visibilitychange', follow);
    document.addEventListener('focusin', remember);
    return () => {
      document.removeEventListener('visibilitychange', follow);
      document.removeEventListener('focusin', remember);
    };
  }, []);

  useEffect(() => {
    keepFocus();
  }, [answers]);
}
