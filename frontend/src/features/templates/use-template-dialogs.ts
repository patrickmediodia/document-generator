/* Remembers which dialog is open, and about which template. */
import {useState} from 'react';

import type {CardActions} from './gallery/template-card';
import {useDeleteDialog} from './delete/use-delete-dialog';
import type {TemplateSummary} from './template-answers';

export interface TemplateDialogState {
  /** The template that the delete dialog asks about. */
  doomed: TemplateSummary | undefined;
  /** The template whose hash is on show. */
  fingerprinted: TemplateSummary | undefined;
  /** Whether one of the dialogs is open. */
  isOpen: boolean;
  cardActions: CardActions;
  cancelDelete: () => void;
  finishDelete: (template: TemplateSummary) => void;
  closeFingerprint: () => void;
}

export function useTemplateDialogs(
  onDeleted: (template: TemplateSummary) => void,
  /** A form covers the gallery, which then keeps no dialog of its own. */
  isCovered: boolean,
): TemplateDialogState {
  const {doomed, ask, cancel, finish} = useDeleteDialog(onDeleted);
  const [fingerprinted, setFingerprinted] = useState<TemplateSummary>();
  if (isCovered && (doomed !== undefined || fingerprinted !== undefined)) {
    cancel();
    setFingerprinted(undefined);
  }

  return {
    doomed,
    fingerprinted,
    isOpen: doomed !== undefined || fingerprinted !== undefined,
    cardActions: {onDelete: ask, onShowFingerprint: setFingerprinted},
    cancelDelete: cancel,
    finishDelete: finish,
    closeFingerprint: () => setFingerprinted(undefined),
  };
}
