/* Keeps focus on the page when a new list takes away what had it. */
import {useEffect, useEffectEvent, useRef} from 'react';
import type {RefObject} from 'react';

export function useKeptFocus(
  arrivedAt: number,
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
  }, [arrivedAt]);
}
