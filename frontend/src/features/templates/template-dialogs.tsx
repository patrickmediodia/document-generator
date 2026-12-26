/* The dialog that opens from a card. */
import type {ReactElement} from 'react';

import {FingerprintDialog} from './gallery/fingerprint-dialog';
import type {TemplateDialogState} from './use-template-dialogs';

export function TemplateDialogs({
  fingerprinted,
  closeFingerprint,
}: TemplateDialogState): ReactElement {
  return (
    <>
      {fingerprinted && (
        <FingerprintDialog
          template={fingerprinted}
          onClose={closeFingerprint}
        />
      )}
    </>
  );
}
