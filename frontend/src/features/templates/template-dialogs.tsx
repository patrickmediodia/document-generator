/* The dialogs that open from a card. */
import type {ReactElement} from 'react';

import {DeleteDialog} from './delete/delete-dialog';
import {FingerprintDialog} from './gallery/fingerprint-dialog';
import type {TemplateDialogState} from './use-template-dialogs';

interface TemplateDialogsProps extends TemplateDialogState {
  /**
   * False while a form covers the gallery, which then shows no dialog of its
   * own.
   */
  isShown: boolean;
  /** The templates whose forms have answers that are not downloaded. */
  unfinished: ReadonlySet<string>;
}

export function TemplateDialogs({
  isShown,
  unfinished,
  doomed,
  fingerprinted,
  cancelDelete,
  finishDelete,
  closeFingerprint,
}: TemplateDialogsProps): ReactElement | null {
  if (!isShown) {
    return null;
  }
  return (
    <>
      {doomed && (
        <DeleteDialog
          template={doomed}
          hasUnfinished={unfinished.has(doomed.id)}
          onCancel={cancelDelete}
          onDeleted={finishDelete}
        />
      )}
      {fingerprinted && (
        <FingerprintDialog
          template={fingerprinted}
          onClose={closeFingerprint}
        />
      )}
    </>
  );
}
