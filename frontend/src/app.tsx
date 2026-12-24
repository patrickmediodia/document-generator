import {
  Body1,
  Card,
  FluentProvider,
  makeStaticStyles,
  makeStyles,
  Title2,
  tokens,
} from '@fluentui/react-components';
import {useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {checkApiHealth} from '@/lib/check-api-health';
import {useSystemTheme} from '@/use-system-theme';

type ApiStatus = 'checking' | 'connected' | 'unavailable';

const statusMessages: Record<ApiStatus, string> = {
  checking: 'Checking the API connection…',
  connected: 'API connected.',
  unavailable: 'API unavailable. Start the backend and reload this page.',
};

const useDocumentStyles = makeStaticStyles({body: {margin: 0}});

const useStyles = makeStyles({
  page: {
    boxSizing: 'border-box',
    minHeight: '100dvh',
    paddingBlock: tokens.spacingVerticalXXXL,
    paddingInline: tokens.spacingHorizontalXXL,
    backgroundColor: tokens.colorNeutralBackground2,
  },
  card: {
    maxWidth: '40rem',
    marginInline: 'auto',
    rowGap: tokens.spacingVerticalM,
  },
  heading: {margin: 0},
  status: {color: tokens.colorNeutralForeground2},
});

function StatusPage() {
  const styles = useStyles();
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking');

  useEffect(() => {
    const controller = new AbortController();

    async function checkApi() {
      try {
        await checkApiHealth(controller.signal);
      } catch {
        if (!controller.signal.aborted) {
          setApiStatus('unavailable');
        }
        return;
      }

      if (!controller.signal.aborted) {
        setApiStatus('connected');
      }
    }

    void checkApi();
    return () => controller.abort();
  }, []);

  return (
    <main className={styles.page}>
      <Card className={styles.card} size="large">
        <Title2 as="h1" className={styles.heading}>
          Documents Generator
        </Title2>
        <Body1 className={styles.status} role="status">
          {statusMessages[apiStatus]}
        </Body1>
      </Card>
    </main>
  );
}

/** The application root, which provides the theme to every screen. */
export function App(): ReactElement {
  useDocumentStyles();
  const theme = useSystemTheme();

  return (
    <FluentProvider theme={theme}>
      <StatusPage />
    </FluentProvider>
  );
}
