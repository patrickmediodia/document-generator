/* Builds the app's router with the client shared by its loaders and pages. */
import type {QueryClient} from '@tanstack/react-query';
import {createRouter} from '@tanstack/react-router';

import {routeTree} from '@/routeTree.gen';

import {ErrorPage} from './error-boundary';

export function createAppRouter(
  queryClient: QueryClient,
): ReturnType<typeof createRouter<typeof routeTree>> {
  return createRouter({
    routeTree,
    context: {queryClient},
    defaultPreload: 'intent',
    defaultPreloadStaleTime: 0,
    defaultErrorComponent: ErrorPage,
    scrollRestoration: true,
  });
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof createAppRouter>;
  }
  interface HistoryState {
    fromGallery?: boolean;
  }
}
