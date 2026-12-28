/* Makes the client that keeps the server's data, with the app's defaults. */
import {notifyManager, QueryClient} from '@tanstack/react-query';

// A change to a list and the message about it then reach the page in one
// redraw, which the cards' movement needs.
notifyManager.setScheduler(queueMicrotask);

export function createQueryClient(): QueryClient {
  // The person asks again, and the app may run here without a network.
  const defaults = {retry: false, networkMode: 'always'} as const;
  return new QueryClient({
    defaultOptions: {queries: defaults, mutations: defaults},
  });
}
