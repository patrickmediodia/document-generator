/* Gives people the next step when their work is unavailable. */
import {Button} from '@fluentui/react-components';
import {LockClosedRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';

import {CenteredState} from '@/components/centered-state';
import {LoadingMessage} from '@/components/loading-message';

import type {SessionState} from './session';
import {Welcome} from './welcome';

function alertOf(message: string | undefined) {
  return message === undefined ? undefined : <p role="alert">{message}</p>;
}

export function SessionPage({
  state,
  retry,
}: {
  state: SessionState;
  retry: () => void;
}): ReactElement | null {
  const again = <Button onClick={retry}>Check again</Button>;
  switch (state.phase) {
    case 'signedOut':
      return (
        <Welcome
          notice={
            <p role="status">
              You’re signed out of {appName}. On a shared computer, sign out of
              your provider and close the browser.
            </p>
          }
          retry={again}
        />
      );
    case 'leaving':
      return <LoadingMessage message="Signing out…" />;
    case 'logoutFailed':
      return (
        <CenteredState
          title="Sign-out failed"
          role="alert"
          icon={<LockClosedRegular />}
          action={<Button onClick={retry}>Retry sign-out</Button>}
        >
          We couldn’t confirm sign-out. Your answers have been cleared. Close
          the browser if you’re sharing this computer.
        </CenteredState>
      );
    case 'open':
      return null;
    case 'checking':
      return <LoadingMessage message="Checking your session…" />;
    case 'failed':
      return (
        <CenteredState
          title="Couldn’t check your session"
          role="alert"
          icon={<LockClosedRegular />}
          action={again}
        >
          Check your connection and try again.
        </CenteredState>
      );
    case 'welcome':
      return <Welcome notice={alertOf(state.message)} retry={again} />;
  }
}
