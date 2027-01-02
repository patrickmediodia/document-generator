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
import {SignedInContext} from '@/features/templates/signed-in';
import {Account} from '@/features/session/account';
import {TabSession} from '@/features/session/session';
import {SessionPage} from '@/features/session/session-page';
import {AppBar} from './app-bar';
import {ErrorBoundary} from './error-boundary';
import {createAppRouter} from './router';
import {holdsAnswers} from '@/lib/answers-at-risk';

import {createQueryClient} from './query-client';
import {useAskBeforeLeaving} from './use-ask-before-leaving';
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

function Workspace({
  signedIn,
  open,
  openedBy,
}: {
  signedIn: boolean;
  open: boolean;
  openedBy: number;
}): ReactElement {
  const [queryClient] = useState(createQueryClient);
  const [router] = useState(() => createAppRouter(queryClient));
  useEffect(() => () => queryClient.clear(), [queryClient]);
  const signedInClient = open && signedIn ? queryClient : undefined;
  useEffect(() => {
    void signedInClient?.refetchQueries({
      type: 'active',
      queryKey: galleryQuery.queryKey,
    });
    void signedInClient?.refetchQueries({
      type: 'active',
      queryKey: binQuery.queryKey,
    });
  }, [signedInClient, openedBy]);
  return (
    <QueryClientProvider client={queryClient}>
      <SignedInContext value={signedIn}>
        <Activity mode={open ? 'visible' : 'hidden'}>
          <RouterProvider router={router} />
        </Activity>
      </SignedInContext>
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
  // A form stays, hidden, while its account cannot be checked.
  const keepsAnswers = !open && state.person !== null && holdsAnswers();
  useAskBeforeLeaving(keepsAnswers);

  return (
    <FluentProvider theme={theme}>
      <ErrorBoundary>
        <AriaLiveAnnouncer>
          <div className={styles.window}>
            {state.phase !== 'choosing' && (
              <AppBar>
                {open && state.person && (
                  <Account name={state.person.name} signOut={session.signOut} />
                )}
              </AppBar>
            )}
            <SessionPage
              state={state}
              keepsAnswers={keepsAnswers}
              retry={session.retry}
            />
            {(open || state.person) && (
              <Workspace
                key={state.generation}
                open={open}
                openedBy={state.openedBy}
                signedIn={state.person !== null}
              />
            )}
          </div>
        </AriaLiveAnnouncer>
      </ErrorBoundary>
    </FluentProvider>
  );
}
