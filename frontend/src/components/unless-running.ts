/* Starts a change on the server only if the tab may, and none like it runs. */
import type {MutationFilters, QueryClient} from '@tanstack/react-query';

import {isWorkLocked} from '@/lib/work-account';

export function unlessRunning(
  client: QueryClient,
  filters: MutationFilters,
  start: () => void,
): void {
  // Not the hook's isPending, which is old until the page is drawn again.
  if (!isWorkLocked() && client.isMutating(filters) === 0) {
    start();
  }
}
