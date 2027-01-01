/* Gives people the next step when their work is unavailable. */
import {Button, makeStyles} from '@fluentui/react-components';
import {LockClosedRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';

import {CenteredState} from '@/components/centered-state';
import {LoadingMessage} from '@/components/loading-message';

import type {SessionState} from './session';
import {Welcome} from './welcome';

const useStyles = makeStyles({
  wait: {
    flexGrow: 1,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    textAlign: 'center',
  },
});

function alertOf(message: string | undefined) {
  return message === undefined ? undefined : <p role="alert">{message}</p>;
}

function focusAction(node: HTMLButtonElement | null) {
  node?.focus();
}

function SignOutFailure({
  phase,
  retry,
}: {
  phase: 'unconfirmed' | 'logoutFailed';
  retry: () => void;
}) {
  const label = phase === 'unconfirmed' ? 'Check again' : 'Retry sign-out';
  return (
    <CenteredState
      title="Sign-out failed"
      role="alert"
      icon={<LockClosedRegular />}
      action={
        <Button ref={focusAction} onClick={retry}>
          {label}
        </Button>
      }
    >
      We couldn’t confirm sign-out. Your answers have been cleared. Close the
      browser if you’re sharing this computer.
    </CenteredState>
  );
}

const waitMessages = {
  checking: 'Checking your session…',
  leaving: 'Signing out…',
};

const titles: Record<Exclude<SessionState['phase'], 'open'>, string> = {
  checking: 'Checking your session',
  welcome: 'Sign in',
  signedOut: 'Sign in',
  leaving: 'Signing out',
  unconfirmed: 'Sign-out failed',
  logoutFailed: 'Sign-out failed',
  failed: 'Couldn’t check your session',
};

function LockedPage({
  phase,
  message,
  retry,
}: {
  phase: Exclude<SessionState['phase'], 'open'>;
  message: string | undefined;
  retry: () => void;
}): ReactElement {
  const styles = useStyles();
  const again = <Button onClick={retry}>Check again</Button>;
  switch (phase) {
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
    case 'unconfirmed':
    case 'logoutFailed':
      return <SignOutFailure phase={phase} retry={retry} />;
    case 'checking':
    case 'leaving':
      return (
        <div className={styles.wait}>
          <LoadingMessage message={waitMessages[phase]} />
        </div>
      );
    case 'failed':
      return (
        <CenteredState
          title="Couldn’t check your session"
          role="alert"
          icon={<LockClosedRegular />}
          action={
            <Button ref={focusAction} onClick={retry}>
              Check again
            </Button>
          }
        >
          Check your connection and try again.
        </CenteredState>
      );
    case 'welcome':
      return <Welcome notice={alertOf(message)} retry={again} />;
  }
}

export function SessionPage({
  state,
  retry,
}: {
  state: SessionState;
  retry: () => void;
}): ReactElement | null {
  if (state.phase === 'open') {
    return null;
  }
  return (
    <>
      <title>{`${titles[state.phase]} - ${appName}`}</title>
      <LockedPage phase={state.phase} message={state.message} retry={retry} />
    </>
  );
}
