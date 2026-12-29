/* Stands in while the recycle bin loads or if its code never arrives. */
import {Button, makeStyles} from '@fluentui/react-components';
import {PlugDisconnectedRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import {CenteredState} from '@/components/centered-state';
import {LoadingMessage} from '@/components/loading-message';

const useStyles = makeStyles({page: {display: 'flex', flexGrow: 1}});

export function BinUnavailable(): ReactElement {
  const styles = useStyles();
  return (
    <main className={styles.page}>
      <CenteredState
        role="alert"
        icon={<PlugDisconnectedRegular />}
        title="Couldn't load the recycle bin."
        action={
          <Button appearance="primary" onClick={() => window.location.reload()}>
            Try again
          </Button>
        }
      >
        Check that the app is running, then try again.
      </CenteredState>
    </main>
  );
}

export function BinLoading(): ReactElement {
  return <LoadingMessage message="Loading the recycle bin…" />;
}
