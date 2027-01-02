/* Gives people the next step when their work is unavailable. */
import {Button, makeStyles} from '@fluentui/react-components';
import {LockClosedRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';
import {appName} from '@/app-name.json';

import {CenteredState} from '@/components/centered-state';
import {focusOnMount} from '@/components/focus-on-mount';
import {LoadingMessage} from '@/components/loading-message';

import type {SessionState} from './session';
import {SignInCard} from './sign-in-card';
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
        <Button ref={focusOnMount} onClick={retry}>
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
  choosing: 'Sign in',
  signedOut: 'Sign in',
  leaving: 'Signing out',
  unconfirmed: 'Sign-out failed',
  logoutFailed: 'Sign-out failed',
  failed: 'Couldn’t check your session',
};

function FailedCheck({
  reason,
  keepsAnswers,
  retry,
}: {
  reason: string | undefined;
  keepsAnswers: boolean;
  retry: () => void;
}): ReactElement {
  return (
    <CenteredState
      title="Couldn’t check your session"
      role="alert"
      icon={<LockClosedRegular />}
      action={
        <Button ref={focusOnMount} onClick={retry}>
          Check again
        </Button>
      }
    >
      {reason ?? 'Check your connection and try again.'}
      {keepsAnswers &&
        ' Your answers are kept until you reload or close this tab.'}
    </CenteredState>
  );
}

function LockedPage({
  state: {phase, message, refusal},
  keepsAnswers,
  retry,
}: {
  state: SessionState & {
    phase: Exclude<SessionState['phase'], 'open' | 'choosing'>;
  };
  keepsAnswers: boolean;
  retry: () => void;
}): ReactElement {
  const styles = useStyles();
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
          onCheck={retry}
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
        <FailedCheck
          reason={refusal}
          keepsAnswers={keepsAnswers}
          retry={retry}
        />
      );
    case 'welcome':
      return <Welcome notice={alertOf(message)} onCheck={retry} />;
  }
}

export function SessionPage({
  state,
  keepsAnswers,
  retry,
}: {
  state: SessionState;
  keepsAnswers: boolean;
  retry: () => void;
}): ReactElement | null {
  const {phase} = state;
  if (phase === 'open') {
    return null;
  }
  return (
    <>
      <title>{`${titles[phase]} - ${appName}`}</title>
      {phase === 'choosing' ? (
        <SignInCard />
      ) : (
        <LockedPage
          state={{...state, phase}}
          keepsAnswers={keepsAnswers}
          retry={retry}
        />
      )}
    </>
  );
}
