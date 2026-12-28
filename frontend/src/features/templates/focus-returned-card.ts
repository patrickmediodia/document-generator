/*
 * Puts focus on the card or link that the person comes back to: after a form,
 * the recycle bin, or "Undo".
 */
import {useEffect, useRef} from 'react';
import type {RefObject} from 'react';

import {cardLinkId} from './gallery/card-link-id';

/**
 * Once the gallery is shown and its list has arrived, focuses the card's link,
 * or the heading if the card is gone. That happens once each time the gallery is
 * shown. Focus that the person has moved meanwhile stays where it is.
 */
export function useReturnedFocus(
  {isShown, isSettled}: {isShown: boolean; isSettled: boolean},
  templateId: string | undefined,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  /** A later request for the list moves nothing. */
  const hasReturnedRef = useRef(false);
  const isReady = isShown && isSettled;
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- A move by the address has no handler in the gallery.
    if (!isShown) {
      hasReturnedRef.current = false;
    }
  }, [isShown]);
  useEffect(() => {
    const isDue = !hasReturnedRef.current && templateId !== undefined;
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- No handler knows which of the drawer's end and the list's arrival is last.
    if (!isReady || !isDue) {
      return;
    }
    hasReturnedRef.current = true;
    // After the page has drawn the cards.
    requestAnimationFrame(() => {
      if (document.activeElement === document.body) {
        const link = document.getElementById(cardLinkId(templateId));
        (link ?? headingRef.current)?.focus();
      }
    });
  }, [isReady, templateId, headingRef]);
}

/** Back from the recycle bin, the way to it has focus again. */
export function useFocusFromBin(
  binVisits: number,
  binLinkRef: RefObject<HTMLAnchorElement | null>,
): void {
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- A move by the address has no handler in the gallery.
    if (binVisits > 0) {
      binLinkRef.current?.focus();
    }
  }, [binVisits, binLinkRef]);
}

/** A card that "Undo" has just brought back. */
export interface RestoredCard {
  templateId: string;
  isRenamed: boolean;
}

/**
 * Focuses the card's link, unless the person has moved on. A message that tells
 * of a new name keeps focus if that would hide it.
 */
function focusCard(
  {templateId, isRenamed}: RestoredCard,
  message: HTMLDivElement | null,
): void {
  const {activeElement, body} = document;
  if (activeElement !== body && message?.contains(activeElement) !== true) {
    return;
  }
  document.getElementById(cardLinkId(templateId))?.focus();
  if (isRenamed && message && message.getBoundingClientRect().bottom < 0) {
    message.focus();
  }
}

export function useFocusRestoredCard(
  restored: RestoredCard | undefined,
  resultRef: RefObject<HTMLDivElement | null>,
): void {
  // An effect, as the card is surely drawn by then. A new object each time.
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- only an effect runs after the card is drawn
    if (restored) {
      focusCard(restored, resultRef.current);
    }
  }, [restored, resultRef]);
}
