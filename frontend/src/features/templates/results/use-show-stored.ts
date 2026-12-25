/*
 * Does what "Show template" asks: moves to the card, then finds out whether the
 * template is still there.
 */
import {useEffect, useRef} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';

import type {AlreadyStored, ResultMessage} from './result-message';
import {getTemplate} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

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
}: ShowStoredOptions): (stored: AlreadyStored) => void {
  const newSignal = useRequestSignal();
  // True from removing the card until the page is drawn without it.
  const isRemovingRef = useRef(false);

  // That redraw can remove the control that had focus, also when the message
  // was dismissed before the answer came.
  useEffect(() => {
    if (isRemovingRef.current && document.activeElement === document.body) {
      (resultRef.current ?? headingRef.current)?.focus();
    }
    isRemovingRef.current = false;
  });

  async function show({template: {id, name}, upload}: AlreadyStored) {
    onReveal();
    // After the page has drawn a card that a search was hiding.
    requestAnimationFrame(() => {
      markedCardRef.current?.scrollIntoView({block: 'center'});
      markedCardRef.current?.focus({preventScroll: true});
    });

    const answer = await getTemplate(id, newSignal());
    if (
      answer.kind !== 'refused' ||
      answer.code !== 'template_not_found' ||
      onScreen === undefined
    ) {
      return;
    }
    isRemovingRef.current = true;
    remove(id);
    replace(onScreen.id, {kind: 'gone', name, upload});
  }

  return (stored) => {
    void show(stored);
  };
}
