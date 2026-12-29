/*
 * Remembers which template the fingerprint dialog is about, and gives focus
 * back to the button that opened it. No button of a card is one of Fluent's
 * places to restore focus to, or a closed form would return to it.
 */
import {useRef, useState} from 'react';

import type {TemplateSummary} from '../template-answers';

export interface TemplateDialogState {
  /** The template whose hash is on show. */
  fingerprinted: TemplateSummary | undefined;
  showFingerprint: (template: TemplateSummary, button: HTMLElement) => void;
  closeFingerprint: () => void;
}

export function useTemplateDialogs(
  /** A form covers the gallery, which then keeps no dialog of its own. */
  isCovered: boolean,
): TemplateDialogState {
  const [fingerprinted, setFingerprinted] = useState<TemplateSummary>();
  const openerRef = useRef<HTMLElement>(null);
  if (isCovered && fingerprinted !== undefined) {
    setFingerprinted(undefined);
  }

  return {
    fingerprinted,
    showFingerprint(template, button) {
      openerRef.current = button;
      setFingerprinted(template);
    },
    closeFingerprint() {
      setFingerprinted(undefined);
      // After the dialog has let go of focus.
      requestAnimationFrame(() => openerRef.current?.focus());
    },
  };
}
