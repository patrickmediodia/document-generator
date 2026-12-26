/* Loads the template that a form is for. */
import {useEffect, useState} from 'react';

import {isTemplateId} from '@/lib/addresses';
import {isDeleted} from '@/lib/is-deleted';
import type {ApiResult} from '@/lib/request-api';

import {loadFormTemplate} from './form-api';
import type {FormTemplate} from './form-template';

type Loading =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'notFound'}
  | {status: 'ready'; template: FormTemplate};

function toState(result: ApiResult<FormTemplate>): Loading {
  if (result.kind === 'ok') {
    return {status: 'ready', template: result.data};
  }
  if (result.kind === 'refused' && isDeleted(result.code)) {
    return {status: 'notFound'};
  }
  const reason = result.kind === 'refused' ? result.message : undefined;
  return {status: 'failed', reason};
}

export function useFormTemplate(templateId: string): {
  loading: Loading;
  retry: () => void;
} {
  const [loading, setLoading] = useState<Loading>(() => ({
    status: isTemplateId(templateId) ? 'loading' : 'notFound',
  }));
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!isTemplateId(templateId)) {
      return undefined;
    }
    const controller = new AbortController();

    async function load() {
      const result = await loadFormTemplate(templateId, controller.signal);
      if (result.kind !== 'cancelled') {
        setLoading(toState(result));
      }
    }

    void load();
    return () => controller.abort();
  }, [templateId, attempt]);

  return {
    loading,
    retry() {
      setLoading({status: 'loading'});
      setAttempt((count) => count + 1);
    },
  };
}
