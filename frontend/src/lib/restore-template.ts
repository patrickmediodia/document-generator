/* The request that brings a template back from the recycle bin. */
import {requestApi} from './request-api';
import type {ApiRequest, ApiResult} from './request-api';
import {binnedUrl} from './template-url';

/** Restoring a template that is in the gallery changes nothing. */
export async function requestRestore<Data>(
  id: string,
  signal: AbortSignal,
  readData: ApiRequest<Data>['readData'],
): Promise<ApiResult<Data>> {
  return requestApi({
    url: `${binnedUrl(id)}/restore`,
    method: 'POST',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData,
  });
}
