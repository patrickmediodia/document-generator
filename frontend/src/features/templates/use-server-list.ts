/*
 * Loads one of the server's lists, and says what the page shows of it. A failure
 * stays on screen while the list is asked for again, unless the person asked.
 */
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {QueryKey} from '@tanstack/react-query';
import {useState} from 'react';

import {dataOf, failureOf} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';

import type {ListData} from './list-cache';

export type ListState<Item> =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'ready'; templates: Item[]};

interface ServerList<Item> {
  list: ListState<Item>;
  /** Empty until the list is loaded. */
  templates: Item[];
  /** A new number each time the server's list arrives. */
  answer: number | undefined;
  /** An answer has come, and no other is on its way. */
  isSettled: boolean;
  /** Asks for a list that has failed, and shows that it is loading. */
  reload: () => void;
}

interface ListRequest<Item> {
  queryKey: QueryKey;
  load: (signal: AbortSignal) => Promise<ApiResult<Item[]>>;
  /** Something is open over the list, which then stays as it is. */
  isCovered: boolean;
}

function toState<Item>(
  data: ListData<Item> | undefined,
  error: Error | null,
): ListState<Item> {
  // Items on screen are worth more than the news that asking failed.
  if (data) {
    return {status: 'ready', templates: data.items};
  }
  if (error === null) {
    return {status: 'loading'};
  }
  const failure = failureOf(error);
  const reason = failure.kind === 'refused' ? failure.message : undefined;
  return {status: 'failed', reason};
}

/** Query forgets an error as it asks again for a list that it never had. */
function useLastError(error: Error | null): [Error | null, () => void] {
  const [lastError, setLastError] = useState<Error | null>(null);
  if (error !== null && error !== lastError) {
    setLastError(error);
  }
  return [error ?? lastError, () => setLastError(null)];
}

export function useServerList<Item>({
  queryKey,
  load,
  isCovered,
}: ListRequest<Item>): ServerList<Item> {
  const client = useQueryClient();
  const {data, error, isFetched, isFetching, refetch} = useQuery({
    queryKey,
    queryFn: async ({signal}): Promise<ListData<Item>> => {
      const items = dataOf(await load(signal));
      const last = client.getQueryData<ListData<Item>>(queryKey);
      return {answer: (last?.answer ?? 0) + 1, items};
    },
    // A page that is opened again starts from nothing.
    gcTime: 0,
    // A return to the tab brings what others did meanwhile.
    refetchOnWindowFocus: isCovered ? false : 'always',
  });
  const [lastError, forgetError] = useLastError(error);

  return {
    list: toState(data, lastError),
    templates: data?.items ?? [],
    answer: data?.answer,
    isSettled: isFetched && !isFetching,
    reload() {
      forgetError();
      void refetch();
    },
  };
}
