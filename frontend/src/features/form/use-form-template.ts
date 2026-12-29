/* Loads the template that a form is for. */
import {useQuery} from '@tanstack/react-query';

import {getTemplateOptions} from '@/api/@tanstack/react-query.gen';
import type {TemplateName} from '@/api/types.gen';
import {isTemplateId} from '@/lib/addresses';
import {failureOf} from '@/lib/api-failure';
import type {Failure} from '@/lib/api-failure';

import {readFormTemplate} from './form-template';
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
  const {data, error, isFetchedAfterMount, isFetching, isSuccess, refetch} =
    useQuery({
      ...getTemplateOptions({path: {template_id: templateId}}),
      select: readFormTemplate,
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
    if (!isFetchedAfterMount || isFetching) {
      return {status: 'loading'};
    }
    return isSuccess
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
