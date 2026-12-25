/* Puts focus back where the person was before they opened a form. */
import {useEffect} from 'react';
import type {RefObject} from 'react';

import {cardLinkId} from './gallery/card-link-id';

/**
 * Once the gallery is ready, focuses the card's link, or the heading if the
 * card is gone. Focus that the person has moved meanwhile stays where it is.
 */
export function useReturnedFocus(
  isReady: boolean,
  templateId: string | undefined,
  headingRef: RefObject<HTMLHeadingElement | null>,
): void {
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- No handler knows which of the drawer's end and the list's arrival is last.
    if (!isReady || templateId === undefined) {
      return;
    }
    // After the page has drawn the cards.
    requestAnimationFrame(() => {
      if (document.activeElement === document.body) {
        const link = document.getElementById(cardLinkId(templateId));
        (link ?? headingRef.current)?.focus();
      }
    });
  }, [isReady, templateId, headingRef]);
}
