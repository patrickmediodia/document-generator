import {useState} from 'react';

import type {TemplateSummary} from '../template-answers';

interface DeleteDialogState {
  /** The template that the dialog asks about. */
  doomed: TemplateSummary | undefined;
  ask: (template: TemplateSummary) => void;
  cancel: () => void;
  finish: (template: TemplateSummary) => void;
}

/** Remembers which template the delete dialog asks about. */
export function useDeleteDialog(
  onDeleted: (template: TemplateSummary) => void,
): DeleteDialogState {
  const [doomed, setDoomed] = useState<TemplateSummary>();

  return {
    doomed,
    ask: setDoomed,
    cancel() {
      setDoomed(undefined);
    },
    finish(template) {
      setDoomed(undefined);
      onDeleted(template);
    },
  };
}
