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
  const label = phase === 'unconfirmed' ? 'Check again' : 'Try again';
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
      You may still be signed in. Your answers were cleared. Make sure you’re
      signed out before you leave this computer.
    </CenteredState>
  );
}

const failedTitle = `Couldn’t open ${appName}`;

const waitMessages = {
  checking: `Opening ${appName}…`,
  leaving: 'Signing out…',
};

const titles: Record<Exclude<SessionState['phase'], 'open'>, string> = {
  checking: `Opening ${appName}`,
  welcome: `Sign in - ${appName}`,
  choosing: `Sign in - ${appName}`,
  signedOut: `Sign in - ${appName}`,
  leaving: `Signing out - ${appName}`,
  unconfirmed: `Sign-out failed - ${appName}`,
  logoutFailed: `Sign-out failed - ${appName}`,
  failed: failedTitle,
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
      title={failedTitle}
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
        ' Your answers are still here. Don’t reload or close this tab.'}
    </CenteredState>
  );
}

function LockedPage({
  state: {phase, message, refusalReason},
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
            <>
              <p role="status">
                You’re signed out of {appName}. On a shared computer, sign out
                of your work account too, then close the browser.
              </p>
              {alertOf(message)}
            </>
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
          reason={refusalReason}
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
      <title>{titles[phase]}</title>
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
