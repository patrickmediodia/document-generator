/* Stands in while the recycle bin loads or if its code never arrives. */
import {
  Button,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {LoadingMessage} from '@/components/loading-message';

/** Stands in for the page when its code does not arrive. */
export function BinUnavailable(): ReactElement {
  return (
    <main>
      <MessageBar intent="error" layout="multiline">
        <MessageBarBody>
          {"Couldn't load the recycle bin. Check that the app is running."}
        </MessageBarBody>
        <MessageBarActions>
          {/* Only a reload asks for the code again. */}
          <Button onClick={() => window.location.reload()}>Try again</Button>
        </MessageBarActions>
      </MessageBar>
    </main>
  );
}

export function BinLoading(): ReactElement {
  return <LoadingMessage message="Loading the recycle bin…" />;
}
