/* Loads the recycle bin's code when it is first opened. */
import {
  Button,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
} from '@fluentui/react-components';
import {lazy, Suspense} from 'react';
import type {ReactElement} from 'react';

import {LoadingMessage} from '@/components/loading-message';

/** Stands in for the page when its code does not arrive. */
function Unavailable(): ReactElement {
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

const Page = lazy(async () => {
  try {
    const loaded = await import('@/features/templates/recycle-bin/bin-page');
    return {default: loaded.BinPage};
  } catch {
    return {default: Unavailable};
  }
});

export function LazyBinPage(): ReactElement {
  return (
    <Suspense fallback={<LoadingMessage message="Loading the recycle bin…" />}>
      <Page />
    </Suspense>
  );
}
