/* Brings the form's template back from the recycle bin. */
import {useState} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';
import {isRecord} from '@/lib/read-json';
import {requestRestore} from '@/lib/restore-template';
import type {TemplateName} from '@/lib/template-name';

/** What the form says about a template that is, or was, in the bin. */
export type BinOutcome = (
  | {kind: 'binned'; sameName?: TemplateName}
  | {kind: 'restored'; oldName: string; name: string}
  /** Deleted for good meanwhile. */
  | {kind: 'purged'}
  /** The reason is the API's own, if it gave one. */
  | {kind: 'restoreFailed'; reason: string | undefined}
) & {
  /** Set when the person was still on the message that asked for this. */
  takesFocus?: boolean;
};

/** The name is all that can differ from the template that the form has. */
async function readName(response: Response): Promise<string | undefined> {
  const body: unknown = await response.json();
  return isRecord(body) && typeof body.name === 'string'
    ? body.name
    : undefined;
}

export function useRestoreTemplate(
  templateId: string,
  onDone: (outcome: BinOutcome) => void,
): {isRestoring: boolean; restore: (oldName: string | undefined) => void} {
  const [isRestoring, setIsRestoring] = useState(false);
  const {newSignal} = useRequestSignal();

  async function send(oldName: string | undefined) {
    setIsRestoring(true);
    const result = await requestRestore(templateId, newSignal(), readName);
    if (result.kind === 'cancelled') {
      return;
    }
    setIsRestoring(false);
    if (result.kind === 'ok') {
      const name = result.data;
      onDone({kind: 'restored', oldName: oldName ?? name, name});
    } else if (
      result.kind === 'refused' &&
      result.code === 'template_not_found'
    ) {
      onDone({kind: 'purged'});
    } else {
      const reason = result.kind === 'refused' ? result.message : undefined;
      onDone({kind: 'restoreFailed', reason});
    }
  }

  return {
    isRestoring,
    restore(oldName) {
      if (!isRestoring) {
        void send(oldName);
      }
    },
  };
}
