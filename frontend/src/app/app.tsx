/* The application root: the theme, the app bar and the pages. */
import {
  AriaLiveAnnouncer,
  FluentProvider,
  makeStaticStyles,
  makeStyles,
  tokens,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {AppBar} from './app-bar';
import {ErrorBoundary} from './error-boundary';
import {Pages} from './pages';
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

  return (
    <FluentProvider theme={theme}>
      <ErrorBoundary>
        <AriaLiveAnnouncer>
          <div className={styles.window}>
            <AppBar />
            <Pages />
          </div>
        </AriaLiveAnnouncer>
      </ErrorBoundary>
    </FluentProvider>
  );
}
