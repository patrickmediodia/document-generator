/*
 * Does what "Show template" asks: moves to the card, then finds out whether the
 * template is still there.
 */
import {useEffect, useRef} from 'react';

import {failureOf} from '@/lib/api-failure';
import {getTemplate} from '@/api/sdk.gen';
import type {TemplateName} from '@/api/types.gen';

import {useGallerySession} from '../gallery-context';
import {missingTemplate} from './describe-upload';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../gallery/use-gallery-refs';

/** A template in the gallery that an uploaded file led to. */
interface Shown {
  template: TemplateName;
  upload: Upload;
}

interface ShowStoredOptions {
  refs: GalleryRefs;
  /** Makes sure that nothing hides the card. */
  onReveal: () => void;
  remove: (templateId: string) => void;
}

const deletedCodes: ReadonlySet<string> = new Set([
  'template_not_found',
  'template_in_recycle_bin',
]);

function isDeleted(code: string): boolean {
  return deletedCodes.has(code);
}

export function useShowStored({
  refs: {markedCardRef, resultRef, headingRef},
  onReveal,
  remove,
}: ShowStoredOptions): (shown: Shown) => void {
  const {id: shownId, replace, watchBin} = useGallerySession().messages;
  // What had focus in the gallery when a card was removed, until it leaves the
  // page.
  const focusedRef = useRef<Element>(null);

  // A redraw that comes before the removal must not end the wait. The message
  // may be gone already, so it cannot be relied on to take the focus.
  useEffect(() => {
    if (focusedRef.current?.isConnected !== false) {
      return;
    }
    focusedRef.current = null;
    if (document.activeElement === document.body) {
      (resultRef.current ?? headingRef.current)?.focus();
    }
  });

  function tellIfGone(error: unknown, {template: {id, name}, upload}: Shown) {
    const failure = failureOf(error);
    if (failure.kind !== 'refused') {
      return;
    }
    if (!isDeleted(failure.code)) {
      return;
    }
    const inRecycleBin = failure.code === 'template_in_recycle_bin';
    // Focus in a form that covers the gallery is not the gallery's to move.
    const gallery = headingRef.current?.closest('main');
    const focused = document.activeElement;
    focusedRef.current = gallery?.contains(focused) === true ? focused : null;
    remove(id);
    replace(shownId, missingTemplate({id, name}, upload, inRecycleBin));
  }

  return (shown) => {
    onReveal();
    // After the page has drawn a card that a search was hiding.
    requestAnimationFrame(() => {
      markedCardRef.current?.scrollIntoView({block: 'center'});
      markedCardRef.current?.focus({preventScroll: true});
    });

    // Not a query: a form that opens meanwhile must not wait for this answer.
    const check = watchBin();
    getTemplate({
      path: {template_id: shown.template.id},
      throwOnError: true,
    })
      .catch((error: unknown) => {
        if (!check.removed.has(shown.template.id)) {
          tellIfGone(error, shown);
        }
      })
      .finally(check.stop);
  };
}
