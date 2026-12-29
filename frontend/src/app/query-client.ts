/* Makes the client that keeps the server's data, with the app's defaults. */
import {notifyManager, QueryClient} from '@tanstack/react-query';

// Query's own timer can bring its news a redraw after the app's state, and
// tests with fake timers would have to drive it.
notifyManager.setScheduler(queueMicrotask);

export function createQueryClient(): QueryClient {
  // The person asks again, and the app may run here without a network.
  const defaults = {retry: false, networkMode: 'always'} as const;
  return new QueryClient({
    defaultOptions: {queries: defaults, mutations: defaults},
  });
}
