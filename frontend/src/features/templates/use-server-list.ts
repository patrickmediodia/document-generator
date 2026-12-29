/*
 * Loads one of the server's lists, and says what the page shows of it. A failure
 * stays on screen while the list is asked for again, unless the person asked.
 */
import {useQuery} from '@tanstack/react-query';
import type {QueryKey, UseQueryOptions} from '@tanstack/react-query';
import {useState} from 'react';

import {failureOf} from '@/lib/api-failure';

export type ListState<Item> =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'ready'; templates: Item[]};

interface ServerList<Item> {
  list: ListState<Item>;
  /** Empty until the list is loaded. */
  templates: Item[];
  /** When the server's list last arrived. */
  arrivedAt: number;
  /** An answer has come, and no other is on its way. */
  isSettled: boolean;
  /** Asks for a list that has failed, and shows that it is loading. */
  reload: () => void;
}

function toState<Item>(
  templates: Item[] | undefined,
  error: unknown,
): ListState<Item> {
  // Items on screen are worth more than the news that asking failed.
  if (templates) {
    return {status: 'ready', templates};
  }
  if (error === null) {
    return {status: 'loading'};
  }
  const failure = failureOf(error);
  const reason = failure.kind === 'refused' ? failure.message : undefined;
  return {status: 'failed', reason};
}

/** Query forgets an error as it asks again for a list that it never had. */
function useLastError(error: unknown): [unknown, () => void] {
  const [lastError, setLastError] = useState<unknown>(null);
  if (error !== null && error !== lastError) {
    setLastError(error);
  }
  return [error ?? lastError, () => setLastError(null)];
}

export function useServerList<Answer, Failed, Item, Key extends QueryKey>({
  query,
  isCovered,
}: {
  query: UseQueryOptions<Answer, Failed, Item[], Key>;
  /** Something is open over the list, which then stays as it is. */
  isCovered: boolean;
}): ServerList<Item> {
  const {data, error, dataUpdatedAt, isFetched, isFetching, refetch} = useQuery(
    // A return to the tab brings what others did meanwhile.
    {...query, refetchOnWindowFocus: !isCovered},
  );
  const [lastError, forgetError] = useLastError(error);

  return {
    list: toState(data, lastError),
    templates: data ?? [],
    arrivedAt: dataUpdatedAt,
    isSettled: isFetched && !isFetching,
    reload() {
      forgetError();
      void refetch();
    },
  };
}
