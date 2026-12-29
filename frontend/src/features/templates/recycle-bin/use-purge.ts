/* Deletes one template in the bin for good. */
import {useMutation, useQueryClient} from '@tanstack/react-query';

import {failureOf} from '@/lib/api-failure';
import type {Failure} from '@/lib/api-failure';

import {useTemplateLists} from '../template-lists';
import {purgeTemplate} from './bin-api';

interface Purge {
  isDeleting: boolean;
  /** Why the last attempt failed. */
  failure: string | undefined;
  confirm: () => void;
}

interface PurgeOptions {
  onPurged: () => void;
  /** The bin no longer has it. */
  onLeftBin: () => void;
}

function hasLeftBin(failure: Failure): boolean {
  return failure.kind === 'refused' && failure.code === 'template_not_found';
}

/** Why it failed, unless the question ends because it has left the bin. */
function reasonOf(error: Error | null): string | undefined {
  if (error === null) {
    return undefined;
  }
  const failure = failureOf(error);
  if (hasLeftBin(failure)) {
    return undefined;
  }
  return failure.kind === 'refused'
    ? failure.message
    : "The app didn't respond. Try again.";
}

export function usePurge(
  templateId: string,
  {onPurged, onLeftBin}: PurgeOptions,
): Purge {
  const client = useQueryClient();
  const {refresh} = useTemplateLists();
  const mutationKey = ['purge', templateId];
  const {mutate, isPending, error} = useMutation({
    mutationKey,
    // Leaving the page does not end a deletion that has been confirmed.
    mutationFn: async () => purgeTemplate(templateId),
    onSuccess: () => onPurged(),
    onError(failed) {
      if (hasLeftBin(failureOf(failed))) {
        onLeftBin();
      }
    },
    onSettled: () => refresh(),
  });

  return {
    isDeleting: isPending,
    failure: reasonOf(error),
    confirm() {
      // Asked anew, as the page may not be drawn since the last press.
      if (client.isMutating({mutationKey}) === 0) {
        mutate();
      }
    },
  };
}
