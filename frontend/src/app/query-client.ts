/* Makes the client that keeps the server's data, with the app's defaults. */
import {notifyManager, QueryClient} from '@tanstack/react-query';

// By default, Query's news waits for a timer and can reach the page a redraw
// after the app's own state. Tests with fake timers need no timer for it either.
notifyManager.setScheduler(queueMicrotask);

export function createQueryClient(): QueryClient {
  // The person asks again, and the app may run here without a network.
  const defaults = {retry: false, networkMode: 'always'} as const;
  return new QueryClient({
    defaultOptions: {queries: defaults, mutations: defaults},
  });
}
