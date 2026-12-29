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
import {useState} from 'react';
import type {ReactElement} from 'react';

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

/** The application root, which provides the theme to every screen. */
export function App(): ReactElement {
  useDocumentStyles();
  const styles = useStyles();
  const theme = useSystemTheme();
  const [queryClient] = useState(createQueryClient);
  const [router] = useState(() => createAppRouter(queryClient));

  return (
    <FluentProvider theme={theme}>
      <ErrorBoundary>
        <AriaLiveAnnouncer>
          <QueryClientProvider client={queryClient}>
            <div className={styles.window}>
              <AppBar />
              <RouterProvider router={router} />
            </div>
          </QueryClientProvider>
        </AriaLiveAnnouncer>
      </ErrorBoundary>
    </FluentProvider>
  );
}
