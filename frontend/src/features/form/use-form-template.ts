/* Loads the template that a form is for. */
import {
  noop,
  QueryObserver,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import {useInsertionEffect} from 'react';

import {formTemplateQuery} from './form-template-query';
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
  const client = useQueryClient();
  // Keeps the template while the form is hidden: React cleans up no insertion
  // effect then, and a form rebuilt from a new read would lose its answers.
  useInsertionEffect(() => {
    const options = {...formTemplateQuery(templateId), enabled: false};
    return new QueryObserver(client, options).subscribe(noop);
  }, [client, templateId]);
  const {data, error, isPending, isFetching, isSuccess, refetch} = useQuery({
    ...formTemplateQuery(templateId),
    select: readFormTemplate,
    enabled: isId,
  });

  function toState(): Loading {
    if (!isId) {
      return {status: 'notFound'};
    }
    if (isPending || isFetching) {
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
