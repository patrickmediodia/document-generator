import {useState} from 'react';

import type {TemplateSummary} from './template-answers';

interface PageDelete {
  /** The template that the dialog asks about. */
  doomed: TemplateSummary | undefined;
  ask: (template: TemplateSummary) => void;
  cancel: () => void;
  finish: (template: TemplateSummary) => void;
}

export function usePageDelete(
  onDeleted: (template: TemplateSummary) => void,
): PageDelete {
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
