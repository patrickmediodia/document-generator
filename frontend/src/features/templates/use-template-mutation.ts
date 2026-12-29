/*
 * Changes one template on the server, with one request at a time for each
 * template, and tells which templates one is running for.
 */
import {
  useMutation,
  useMutationState,
  useQueryClient,
} from '@tanstack/react-query';

import type {TemplateName} from '@/api/types.gen';
import {failureOf} from '@/lib/api-failure';
import type {Failure} from '@/lib/api-failure';

import {useTemplateLists} from './template-lists';

interface TemplateMutationOptions<Data> {
  /** The same for every part of the page that asks for this change. */
  action: 'delete' | 'restore';
  send: (templateId: string) => Promise<Data>;
  onSuccess: (data: Data, template: TemplateName) => void;
  onError: (failure: Failure, template: TemplateName) => void;
}

export interface TemplateMutation {
  /** The templates that a request is running for. */
  pending: ReadonlySet<string>;
  /** Ignored while one runs for this template. */
  run: (template: TemplateName) => void;
}

function templateIdOf(variables: unknown): string | undefined {
  return typeof variables === 'object' &&
    variables !== null &&
    'id' in variables &&
    typeof variables.id === 'string'
    ? variables.id
    : undefined;
}

export function useTemplateMutation<Data>({
  action,
  send,
  onSuccess,
  onError,
}: TemplateMutationOptions<Data>): TemplateMutation {
  const client = useQueryClient();
  const {refresh} = useTemplateLists();
  const mutationKey = [action];
  const {mutate} = useMutation({
    mutationKey,
    // Leaving the page does not end a change that has been asked for.
    mutationFn: async ({id}: TemplateName) => send(id),
    onSuccess,
    onError: (error, template) => onError(failureOf(error), template),
    // Also after a failure, as what became of the template is not known.
    onSettled: () => refresh(),
  });
  const running = useMutationState({
    filters: {mutationKey, status: 'pending'},
    select: ({state}) => templateIdOf(state.variables),
  });

  return {
    pending: new Set(running.filter((id) => id !== undefined)),
    run(template) {
      // Asked anew, as the page may not be drawn since the last press.
      const isRunning = client.isMutating({
        mutationKey,
        predicate: ({state}) => templateIdOf(state.variables) === template.id,
      });
      if (isRunning === 0) {
        mutate(template);
      }
    },
  };
}
