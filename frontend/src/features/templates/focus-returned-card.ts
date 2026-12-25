/* Puts focus back where the person was before they opened a form. */
import type {RefObject} from 'react';

import {cardLinkId} from './gallery/card-link-id';

/**
 * Focuses the card's link, or the heading if the card is gone. Focus that the
 * person has moved meanwhile stays where it is.
 */
export function focusReturnedCard(
  templateId: string | undefined,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  if (templateId === undefined) {
    return;
  }
  // After the page has drawn the cards.
  requestAnimationFrame(() => {
    if (document.activeElement === document.body) {
      const link = document.getElementById(cardLinkId(templateId));
      (link ?? headingRef.current)?.focus();
    }
  });
}
