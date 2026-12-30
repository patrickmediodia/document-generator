/* Tracks the single open card dialog and restores focus on dismissal. */
import {useState} from 'react';
import type {RefObject} from 'react';

import {cardLinkId} from './card-link-id';
import type {TemplateSummary} from '../template-answers';

type Selection =
  | {kind: 'fingerprint'; template: TemplateSummary; button: HTMLElement}
  | {kind: 'preview'; template: TemplateSummary};

export interface TemplateDialogState {
  selection: Selection | undefined;
  showFingerprint: (template: TemplateSummary, button: HTMLElement) => void;
  showPreview: (template: TemplateSummary) => void;
  dismiss: () => void;
  leave: () => void;
}

export function useTemplateDialogs(
  isCovered: boolean,
  headingRef: RefObject<HTMLHeadingElement | null>,
): TemplateDialogState {
  const [selection, setSelection] = useState<Selection>();
  if (isCovered && selection) {
    setSelection(undefined);
  }

  return {
    selection,
    showFingerprint(template, button) {
      setSelection({kind: 'fingerprint', template, button});
    },
    showPreview(template) {
      setSelection({kind: 'preview', template});
    },
    dismiss() {
      setSelection(undefined);
      // Wait until Fluent releases the focus trap.
      requestAnimationFrame(() => {
        if (!selection || document.activeElement !== document.body) {
          return;
        }
        const target =
          selection.kind === 'preview'
            ? document.getElementById(cardLinkId(selection.template.id))
            : selection.button;
        (target?.isConnected === true ? target : headingRef.current)?.focus({
          preventScroll: true,
        });
      });
    },
    leave: () => setSelection(undefined),
  };
}
