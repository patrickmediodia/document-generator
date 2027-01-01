/* Deletes one template in the bin for good. */
import {useState} from 'react';
import {useMutation, useQueryClient} from '@tanstack/react-query';

import {deleteForGood} from '@/api/sdk.gen';
import {unlessRunning} from '@/components/unless-running';
import {failureOf} from '@/lib/api-failure';
import type {Failure} from '@/lib/api-failure';

import {denialReason} from '../denied';
import {useTemplateLists} from '../template-lists';

interface Purge {
  isDeleting: boolean;
  /** Why the last attempt failed. */
  failure: string | undefined;
  id: number;
  dismiss: () => void;
  confirm: () => void;
}

interface PurgeOptions {
  onDenied: (reason: string) => void;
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
  if (
    failure.kind === 'cancelled' ||
    hasLeftBin(failure) ||
    denialReason(failure) !== undefined
  ) {
    return undefined;
  }
  return failure.kind === 'refused'
    ? failure.message
    : "The app didn't respond.";
}

async function purgeTemplate(id: string): Promise<void> {
  await deleteForGood({path: {template_id: id}, throwOnError: true});
}

export function usePurge(
  templateId: string,
  {onPurged, onLeftBin, onDenied}: PurgeOptions,
): Purge {
  const client = useQueryClient();
  const [id, setId] = useState(0);
  const {refresh, revokeDeletion} = useTemplateLists();
  const mutationKey = ['purge', templateId];
  const {mutate, isPending, error, submittedAt, reset} = useMutation({
    mutationKey,
    // Leaving the page does not end a deletion that has been confirmed.
    mutationFn: async () => purgeTemplate(templateId),
    onSuccess: onPurged,
    onError(failed) {
      const failure = failureOf(failed);
      const reason = denialReason(failure);
      if (reason !== undefined) {
        revokeDeletion(templateId);
        onDenied(reason);
      } else if (hasLeftBin(failure)) {
        onLeftBin();
      }
    },
    onSettled: () => refresh(),
  });

  if (error && id !== submittedAt) {
    setId(submittedAt);
  }
  return {
    isDeleting: isPending,
    failure: reasonOf(error),
    id,
    dismiss: reset,
    confirm: () => unlessRunning(client, {mutationKey}, mutate),
  };
}
