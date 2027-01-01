/*
 * Puts focus on the card or link that the person comes back to: after a form,
 * the recycle bin, or "Undo".
 */
import {useEffect, useRef} from 'react';
import type {RefObject} from 'react';

import {cardLinkId} from './card-link-id';

/**
 * Once the gallery is ready, focuses the card's link, or the heading if the
 * card is gone. Focus that the person has moved meanwhile stays where it is.
 */
export function useReturnedFocus(
  {isShown, isSettled}: {isShown: boolean; isSettled: boolean},
  templateId: string | undefined,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  /** A later request for the list moves nothing. */
  const hasReturnedRef = useRef(false);
  useEffect(() => {
    if (!isShown) {
      hasReturnedRef.current = false;
    }
    if (
      !isShown ||
      !isSettled ||
      hasReturnedRef.current ||
      templateId === undefined
    ) {
      return undefined;
    }
    const frame = requestAnimationFrame(() => {
      hasReturnedRef.current = true;
      if (document.activeElement === document.body) {
        document.getElementById(cardLinkId(templateId))?.focus();
        if (document.activeElement === document.body) {
          headingRef.current?.focus();
        }
      }
    });
    return () => cancelAnimationFrame(frame);
  }, [isShown, isSettled, templateId, headingRef]);
}

/** Back from the recycle bin, the way to it has focus again. */
export function useFocusFromBin(
  fromBin: boolean,
  moreButtonRef: RefObject<HTMLButtonElement | null>,
): void {
  const targetRef = fromBin ? moreButtonRef : null;
  useEffect(() => {
    targetRef?.current?.focus();
  }, [targetRef]);
}

/** A card that "Undo" has just brought back. */
interface RestoredCard {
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
  messageId: number,
  resultRef: RefObject<HTMLDivElement | null>,
): (card: RestoredCard) => void {
  const pendingRef = useRef<RestoredCard | undefined>(undefined);
  useEffect(() => {
    const card = pendingRef.current;
    pendingRef.current = undefined;
    if (card) {
      focusCard(card, resultRef.current);
    }
  }, [messageId, resultRef]);

  return (card) => {
    pendingRef.current = card;
  };
}
