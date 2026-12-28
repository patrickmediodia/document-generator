/* The requests the recycle bin's page makes. */
import type {DeletedTemplate as ApiDeleted} from '@/api/types.gen';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';

export type DeletedTemplate = Omit<ApiDeleted, 'sha256'>;

export async function listDeleted(
  signal: AbortSignal,
): Promise<ApiResult<DeletedTemplate[]>> {
  return requestApi({
    send: async (api, options) => api.listRecycleBin(options),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read: ({templates}) => templates,
  });
}

export async function purgeTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<null>> {
  return requestApi({
    send: async (api, options) =>
      api.deleteForGood({...options, path: {template_id: id}}),
    expectedStatuses: [204],
    timeLimitMs: 10_000,
    signal,
    // The status is the whole answer.
    read: () => null,
  });
}
