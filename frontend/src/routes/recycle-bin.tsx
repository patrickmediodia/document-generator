/* Opens the recycle bin and starts its list. */
import {noop} from '@tanstack/react-query';
import {createFileRoute} from '@tanstack/react-router';

import {appName} from '@/app-name.json';
import {BinLoading, BinUnavailable} from '@/app/bin-page-states';
import {ErrorBoundary} from '@/app/error-boundary';
import {BinPage} from '@/features/templates/recycle-bin/bin-page';
import {binQuery} from '@/features/templates/template-lists';

export const Route = createFileRoute('/recycle-bin')({
  loader: ({context, cause}) => {
    if (cause === 'enter') {
      void context.queryClient.query(binQuery).catch(noop);
    }
  },
  head: () => ({meta: [{title: `Recycle bin - ${appName}`}]}),
  pendingComponent: BinLoading,
  errorComponent: BinUnavailable,
  component: () => (
    <ErrorBoundary>
      <BinPage />
    </ErrorBoundary>
  ),
});
