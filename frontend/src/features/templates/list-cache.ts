/* Changes a list of the server's data that the page keeps. */
import type {QueryClient, QueryKey} from '@tanstack/react-query';

export interface ListData<Item> {
  /** How many answers of the server have filled the list. */
  answer: number;
  items: Item[];
}

/** Gives up a request that runs, and asks for the list again. */
export function askListAgain(client: QueryClient, queryKey: QueryKey): void {
  const filter = {queryKey, exact: true};
  void client.cancelQueries(filter);
  void client.invalidateQueries(filter);
}

/** Changes the list at once, ahead of the server's next answer. */
export function changeList<Item>(
  client: QueryClient,
  queryKey: QueryKey,
  change: (items: Item[]) => Item[],
): void {
  const filter = {queryKey, exact: true};
  const isAsking = client.isFetching(filter) > 0;
  // A list asked for before the change would undo it.
  if (isAsking) {
    void client.cancelQueries(filter);
  }
  client.setQueryData<ListData<Item>>(
    queryKey,
    (last) => last && {...last, items: change(last.items)},
  );
  if (isAsking) {
    void client.invalidateQueries(filter);
  }
}
