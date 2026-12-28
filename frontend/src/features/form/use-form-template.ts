/* Loads the template that a form is for. */
import {useQuery} from '@tanstack/react-query';

import type {TemplateName} from '@/api/types.gen';
import {isTemplateId} from '@/lib/addresses';
import {dataOf, failureOf} from '@/lib/request-api';
import type {Failure} from '@/lib/request-api';

import {loadFormTemplate} from './form-api';
import type {FormTemplate} from './form-template';

type Loading =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'notFound'}
  | {status: 'binned'; sameName: TemplateName | undefined}
  | {status: 'purged'}
  | {status: 'ready'; template: FormTemplate};

function toFailedState(failure: Failure): Loading {
  if (failure.kind === 'refused') {
    if (failure.code === 'template_in_recycle_bin') {
      return {status: 'binned', sameName: failure.sameName};
    }
    if (failure.code === 'template_not_found') {
      return {status: 'purged'};
    }
  }
  const reason = failure.kind === 'refused' ? failure.message : undefined;
  return {status: 'failed', reason};
}

export function useFormTemplate(templateId: string): {
  loading: Loading;
  retry: () => void;
} {
  const isId = isTemplateId(templateId);
  const {data, error, isFetchedAfterMount, isPending, refetch} = useQuery({
    queryKey: ['templates', templateId],
    queryFn: async ({signal}) =>
      dataOf(await loadFormTemplate(templateId, signal)),
    enabled: isId,
    // A form reads its template anew, and shows nothing older.
    gcTime: 0,
    refetchOnMount: 'always',
    // What the person has put in the form stays.
    refetchOnWindowFocus: false,
  });

  function toState(): Loading {
    if (!isId) {
      return {status: 'notFound'};
    }
    if (!isFetchedAfterMount || isPending) {
      return {status: 'loading'};
    }
    return data
      ? {status: 'ready', template: data}
      : toFailedState(failureOf(error));
  }

  return {
    loading: toState(),
    retry() {
      void refetch();
    },
  };
}
