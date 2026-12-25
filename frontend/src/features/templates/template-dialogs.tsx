/* The dialogs that open from a card. */
import type {ReactElement} from 'react';

import {DeleteDialog} from './delete/delete-dialog';
import {FingerprintDialog} from './gallery/fingerprint-dialog';
import type {TemplateDialogState} from './use-template-dialogs';

export function TemplateDialogs({
  doomed,
  fingerprinted,
  cancelDelete,
  finishDelete,
  closeFingerprint,
}: TemplateDialogState): ReactElement {
  return (
    <>
      {doomed && (
        <DeleteDialog
          template={doomed}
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
