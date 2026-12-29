/* Starts a change on the server only while none like it runs. */
import type {MutationFilters, QueryClient} from '@tanstack/react-query';

export function unlessRunning(
  client: QueryClient,
  filters: MutationFilters,
  start: () => void,
): void {
  // Not the hook's isPending, which is old until the page is drawn again.
  if (client.isMutating(filters) === 0) {
    start();
  }
}
