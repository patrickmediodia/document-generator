/*
 * Keeps focus on the page when a list from the server takes away what had it,
 * such as after a return to the tab.
 */
import {useEffect, useEffectEvent, useRef} from 'react';
import type {RefObject} from 'react';

/**
 * Focus stays put while something is open over the page. Otherwise it goes to
 * the heading if what had it has gone.
 */
export function useKeptFocus(
  /** A new number each time the server's list arrives. */
  answer: number | undefined,
  isCovered: boolean,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  /** What last had focus in the page, leaving out what is open over it. */
  const focusedRef = useRef<Element>(null);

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
    function remember(event: FocusEvent) {
      note(event);
    }

    document.addEventListener('focusin', remember);
    return () => document.removeEventListener('focusin', remember);
  }, []);

  useEffect(() => {
    keepFocus();
  }, [answer]);
}
