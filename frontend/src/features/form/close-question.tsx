/* The question before a form's answers are lost. */
import type {ReactElement} from 'react';

import {ConfirmDialog} from './download/confirm-dialog';

/** What the app and a form tell each other about closing it. */
export interface Closing {
  /** Something asked to close the form, which holds what would be lost. */
  isAsked: boolean;
  onStay: () => void;
  onDiscard: () => void;
  onHasSomethingToLose: (hasSomethingToLose: boolean) => void;
}

interface CloseQuestionProps {
  templateName: string;
  /** False when the template is deleted, so no document can be made. */
  canDownload: boolean;
  onStay: () => void;
  onDiscard: () => void;
}

export function CloseQuestion({
  templateName,
  canDownload,
  onStay,
  onDiscard,
}: CloseQuestionProps): ReactElement {
  return (
    <ConfirmDialog
      title="Close without saving?"
      stayLabel="Keep editing"
      goOnLabel="Discard answers"
      isStayMain
      onStay={onStay}
      onGoOn={onDiscard}
      onDismiss={onStay}
    >
      {`Your answers in "${templateName}" will be lost.`}
      {canDownload && ' Download the Word file first to keep them.'}
    </ConfirmDialog>
  );
}
