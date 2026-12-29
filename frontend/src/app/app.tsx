/* The application root: the theme, the app bar and the pages. */
import {
  AriaLiveAnnouncer,
  FluentProvider,
  makeStaticStyles,
  makeStyles,
  tokens,
} from '@fluentui/react-components';
import {QueryClientProvider} from '@tanstack/react-query';
import {RouterProvider} from '@tanstack/react-router';
import {Activity, useEffect, useState, useSyncExternalStore} from 'react';
import type {ReactElement} from 'react';

import {binQuery, galleryQuery} from '@/features/templates/template-lists';
import {Account} from '@/features/session/account';
import {TabSession} from '@/features/session/session';
import {SessionPage} from '@/features/session/session-page';
import {AppBar} from './app-bar';
import {ErrorBoundary} from './error-boundary';
import {createAppRouter} from './router';
import {createQueryClient} from './query-client';
import {useSystemTheme} from './use-system-theme';

const useDocumentStyles = makeStaticStyles({body: {margin: 0}});

const useStyles = makeStyles({
  window: {
    minHeight: '100dvh',
    display: 'flex',
    flexDirection: 'column',
    backgroundColor: tokens.colorNeutralBackground2,
  },
});

function Workspace({signedIn}: {signedIn: boolean}): ReactElement {
  const [queryClient] = useState(createQueryClient);
  const [router] = useState(() => createAppRouter(queryClient));
  // Activity reconnects effects on resume. Refresh permissions and interrupted
  // reads, but never refetch the template under a completed field.
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- Activity reconnects with unchanged props only after the query observers mount again
    if (signedIn) {
      void queryClient.refetchQueries({
        type: 'active',
        queryKey: galleryQuery.queryKey,
      });
      void queryClient.refetchQueries({
        type: 'active',
        queryKey: binQuery.queryKey,
      });
      void queryClient.refetchQueries({
        type: 'active',
        predicate: (query) => query.state.status === 'error',
      });
    }
  }, [queryClient, signedIn]);
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}

/** The application root, which provides the theme to every screen. */
export function App(): ReactElement {
  useDocumentStyles();
  const styles = useStyles();
  const theme = useSystemTheme();
  const [session] = useState(() => new TabSession());
  const state = useSyncExternalStore(session.subscribe, session.snapshot);
  const open = state.phase === 'open';

  return (
    <FluentProvider theme={theme}>
      <ErrorBoundary>
        <AriaLiveAnnouncer>
          <div className={styles.window}>
            <AppBar>
              {open && state.person && (
                <Account name={state.person.name} signOut={session.signOut} />
              )}
            </AppBar>
            <SessionPage state={state} retry={session.retry} />
            {(open || state.person) && (
              <Activity mode={open ? 'visible' : 'hidden'}>
                <Workspace
                  key={state.generation}
                  signedIn={state.person !== null}
                />
              </Activity>
            )}
          </div>
        </AriaLiveAnnouncer>
      </ErrorBoundary>
    </FluentProvider>
  );
}
