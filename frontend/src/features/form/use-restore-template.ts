/* Brings the form's template back from the recycle bin. */
import {useMutation, useQueryClient} from '@tanstack/react-query';
import {useEffect, useRef} from 'react';

import type {TemplateName} from '@/api/types.gen';
import {dataOf, failureOf} from '@/lib/request-api';
import {requestRestore} from '@/lib/restore-template';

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

interface Restoring {
  /** The name that the template had, if the form knows one. */
  oldName: string | undefined;
  signal: AbortSignal;
}

export function useRestoreTemplate(
  templateId: string,
  onDone: (outcome: BinOutcome) => void,
): {isRestoring: boolean; restore: (oldName: string | undefined) => void} {
  const client = useQueryClient();
  const sentRef = useRef<AbortController>(null);
  // Without what asked for it, nothing is left to hear the answer.
  useEffect(() => () => sentRef.current?.abort(), []);
  const mutationKey = ['restore-form', templateId];
  const {mutate, isPending} = useMutation({
    mutationKey,
    mutationFn: async ({signal}: Restoring) =>
      dataOf(
        await requestRestore(
          templateId,
          signal,
          // The name is all that can differ from the form's template.
          ({name}) => name,
        ),
      ),
    onSuccess(name, {oldName}) {
      onDone({kind: 'restored', oldName: oldName ?? name, name});
    },
    onError(error) {
      const failure = failureOf(error);
      if (failure.kind === 'cancelled') {
        return;
      }
      if (failure.kind === 'refused' && failure.code === 'template_not_found') {
        onDone({kind: 'purged'});
      } else {
        const reason = failure.kind === 'refused' ? failure.message : undefined;
        onDone({kind: 'restoreFailed', reason});
      }
    },
  });

  return {
    isRestoring: isPending,
    restore(oldName) {
      // Asked anew, as the page may not be drawn since the last press.
      if (client.isMutating({mutationKey}) === 0) {
        sentRef.current = new AbortController();
        mutate({oldName, signal: sentRef.current.signal});
      }
    },
  };
}
