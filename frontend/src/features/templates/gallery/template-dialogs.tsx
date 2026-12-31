/* Chooses which dialog to show for a gallery card. */
import type {ReactElement} from 'react';

import {FingerprintDialog} from './fingerprint-dialog';
import {PreviewDialog} from './preview-dialog';
import type {TemplateDialogState} from './use-template-dialogs';

export function TemplateDialogs({
  selection,
  dismiss,
  leave,
}: TemplateDialogState): ReactElement | null {
  if (!selection) {
    return null;
  }
  if (selection.kind === 'fingerprint') {
    return (
      <FingerprintDialog template={selection.template} onClose={dismiss} />
    );
  }
  return (
    <PreviewDialog
      key={selection.template.id}
      template={selection.template}
      onClose={dismiss}
      onLeave={leave}
    />
  );
}
