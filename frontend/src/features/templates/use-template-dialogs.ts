/* Remembers which template the fingerprint dialog is about. */
import {useState} from 'react';

import type {TemplateSummary} from './template-answers';

export interface TemplateDialogState {
  /** The template whose hash is on show. */
  fingerprinted: TemplateSummary | undefined;
  showFingerprint: (template: TemplateSummary) => void;
  closeFingerprint: () => void;
}

export function useTemplateDialogs(
  /** A form covers the gallery, which then keeps no dialog of its own. */
  isCovered: boolean,
): TemplateDialogState {
  const [fingerprinted, setFingerprinted] = useState<TemplateSummary>();
  if (isCovered && fingerprinted !== undefined) {
    setFingerprinted(undefined);
  }

  return {
    fingerprinted,
    showFingerprint: setFingerprinted,
    closeFingerprint: () => setFingerprinted(undefined),
  };
}
