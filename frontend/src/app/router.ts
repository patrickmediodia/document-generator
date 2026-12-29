/* Builds the app's router with the client shared by its loaders and pages. */
import type {QueryClient} from '@tanstack/react-query';
import {createRouter} from '@tanstack/react-router';

import {routeTree} from '@/routeTree.gen';

import {ErrorPage} from './error-boundary';

export function createAppRouter(
  queryClient: QueryClient,
): ReturnType<typeof createRouter<typeof routeTree>> {
  const router = createRouter({
    routeTree,
    context: {
      queryClient,
      isTemplateOpen: (id: string): boolean =>
        router.state.matches.some(
          (match) =>
            match.routeId === '/_library/templates/$templateId' &&
            match.params.templateId === id,
        ),
    },
    defaultPreload: 'intent',
    defaultPreloadStaleTime: 0,
    defaultErrorComponent: ErrorPage,
    scrollRestoration: true,
  });
  return router;
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof createAppRouter>;
  }
  interface HistoryState {
    fromGallery?: boolean;
  }
}
