/* The request that brings a template back from the recycle bin. */
import type {Template} from '@/api/types.gen';

import {requestApi} from './request-api';
import type {ApiRequest, ApiResult} from './request-api';

/** Restoring a template that is in the gallery changes nothing. */
export async function requestRestore<Data>(
  id: string,
  signal: AbortSignal,
  read: ApiRequest<Template, Data>['read'],
): Promise<ApiResult<Data>> {
  return requestApi({
    send: async (api, options) =>
      api.restoreTemplate({...options, path: {template_id: id}}),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read,
  });
}
