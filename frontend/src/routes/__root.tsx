/* Gives every page the app shell and the shared query client. */
import {createRootRouteWithContext} from '@tanstack/react-router';
import type {QueryClient} from '@tanstack/react-query';

import {appName} from '@/app-name.json';
import {AppShell} from '@/app/app-shell';
import {NotFoundPage} from '@/app/not-found-page';

export const Route = createRootRouteWithContext<{
  queryClient: QueryClient;
  isTemplateOpen: (id: string) => boolean;
}>()({
  head: () => ({meta: [{title: appName}]}),
  component: AppShell,
  notFoundComponent: NotFoundPage,
});
