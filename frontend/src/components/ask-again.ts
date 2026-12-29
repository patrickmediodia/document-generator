/* Asks the server again for data that a change may have made old. */
import type {QueryClient, QueryKey} from '@tanstack/react-query';

/** Keeps what the page has until the new answer arrives. */
export function askAgain(client: QueryClient, queryKey: QueryKey): void {
  // Invalidating alone would join a first request that still runs.
  void client.cancelQueries({queryKey});
  void client.invalidateQueries({queryKey});
}
