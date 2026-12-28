/*
 * Does what "Show template" asks: moves to the card, then finds out whether the
 * template is still there.
 */
import {useMutation} from '@tanstack/react-query';
import {useEffect, useRef} from 'react';

import {isDeleted} from '@/lib/is-deleted';
import {dataOf, failureOf} from '@/lib/request-api';
import type {TemplateName} from '@/api/types.gen';

import type {ResultMessage} from './result-message';
import {getTemplate} from '../templates-api';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

/** A template in the gallery that an uploaded file led to. */
interface Shown {
  template: TemplateName;
  upload: Upload;
}

/** What "Show template" was pressed for. */
interface Asked extends Shown {
  /** The number of the message that was on screen. */
  shownResult: number | undefined;
}

interface ShowStoredOptions {
  refs: GalleryRefs;
  /** The message on screen. */
  result: {id: number} | undefined;
  /** Makes sure that nothing hides the card. */
  onReveal: () => void;
  remove: (templateId: string) => void;
  replace: (resultId: number, message: ResultMessage) => void;
}

export function useShowStored({
  refs: {markedCardRef, resultRef, headingRef},
  result: onScreen,
  onReveal,
  remove,
  replace,
}: ShowStoredOptions): (shown: Shown) => void {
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

  /** Says so if the template turns out not to be in the gallery. */
  function tellIfGone(
    error: Error,
    {template: {id, name}, upload, shownResult}: Asked,
  ) {
    const failure = failureOf(error);
    if (failure.kind !== 'refused' || shownResult === undefined) {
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
    replace(shownResult, {kind: 'gone', name, inRecycleBin, upload});
  }

  const {mutate: lookUp} = useMutation({
    mutationFn: async ({template}: Asked) =>
      dataOf(await getTemplate(template.id, new AbortController().signal)),
    onError: tellIfGone,
  });

  return (shown) => {
    onReveal();
    // After the page has drawn a card that a search was hiding.
    requestAnimationFrame(() => {
      markedCardRef.current?.scrollIntoView({block: 'center'});
      markedCardRef.current?.focus({preventScroll: true});
    });

    lookUp({...shown, shownResult: onScreen?.id});
  };
}
