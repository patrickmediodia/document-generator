/*
 * Does what "Show template" asks: moves to the card, then finds out whether the
 * template is still there.
 */
import {useEffect, useRef} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';
import {isDeleted} from '@/lib/is-deleted';
import type {TemplateName} from '@/lib/template-name';

import type {ResultMessage} from './result-message';
import {getTemplate} from '../templates-api';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

/** A template in the gallery that an uploaded file led to. */
interface Shown {
  template: TemplateName;
  upload: Upload;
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
  const {newSignal} = useRequestSignal();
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

  async function show({template: {id, name}, upload}: Shown) {
    onReveal();
    // After the page has drawn a card that a search was hiding.
    requestAnimationFrame(() => {
      markedCardRef.current?.scrollIntoView({block: 'center'});
      markedCardRef.current?.focus({preventScroll: true});
    });

    const answer = await getTemplate(id, newSignal());
    if (answer.kind !== 'refused' || onScreen === undefined) {
      return;
    }
    if (!isDeleted(answer.code)) {
      return;
    }
    const inRecycleBin = answer.code === 'template_in_recycle_bin';
    // Focus in a form that covers the gallery is not the gallery's to move.
    const gallery = headingRef.current?.closest('main');
    const focused = document.activeElement;
    focusedRef.current = gallery?.contains(focused) === true ? focused : null;
    remove(id);
    replace(onScreen.id, {kind: 'gone', name, inRecycleBin, upload});
  }

  return (shown) => {
    void show(shown);
  };
}
