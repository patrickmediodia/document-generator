/* The requests the recycle bin's page makes, and what they answer. */
import type {components} from '@/api-types';
import {isCount, isRecord, readEach} from '@/lib/read-json';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';
import {binnedUrl, recycleBinPath} from '@/lib/template-url';

export type DeletedTemplate = Omit<
  components['schemas']['DeletedTemplate'],
  'sha256'
>;

function readDeleted(value: unknown): DeletedTemplate | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const {id, name, size} = value;
  const {deleted_at: deletedAt, days_left: daysLeft} = value;
  if (
    typeof id !== 'string' ||
    typeof name !== 'string' ||
    typeof deletedAt !== 'string' ||
    Number.isNaN(Date.parse(deletedAt)) ||
    !isCount(daysLeft) ||
    !isCount(size)
  ) {
    return undefined;
  }
  return {id, name, deleted_at: deletedAt, days_left: daysLeft, size};
}

export async function listDeleted(
  signal: AbortSignal,
): Promise<ApiResult<DeletedTemplate[]>> {
  return requestApi({
    url: recycleBinPath,
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: async (response) => {
      const body: unknown = await response.json();
      return isRecord(body) ? readEach(body.templates, readDeleted) : undefined;
    },
  });
}

export async function purgeTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<null>> {
  return requestApi({
    url: binnedUrl(id),
    method: 'DELETE',
    expectedStatuses: [204],
    timeLimitMs: 10_000,
    signal,
    // The status is the whole answer.
    readData: () => Promise.resolve(null),
  });
}
