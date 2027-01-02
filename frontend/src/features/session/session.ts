/* Checks this tab's session and decides whether its work can resume. */
import {QueryClient} from '@tanstack/react-query';

import {getSessionApiSessionGetOptions} from '@/api/@tanstack/react-query.gen';
import {
  getSessionApiSessionGet,
  signOutApiSessionLogoutPost,
} from '@/api/sdk.gen';
import {fetchWithin} from '@/lib/api-config';
import {failureOf} from '@/lib/api-failure';
import {forgetCleared, noteAccountChange} from '@/lib/answers-at-risk';
import type {Person, Session} from '@/api/types.gen';
import {
  dropWaiting,
  endWork,
  lockWork,
  openWork,
  releaseWork,
} from '@/lib/work-account';

const logoutDeadlineMs = 10_000;
const signInAddress = '/sign-in';
const ended =
  'You’ve been signed out. Any unsaved answers were lost. Sign in to start again.';
const stillOut = new Map([
  [undefined, 'You’re not signed in yet. Select Sign in to try again.'],
  [
    ended,
    'You’re not signed in yet. Any unsaved answers were lost. Select Sign in to try again.',
  ],
]);

type Phase =
  | 'checking'
  | 'failed'
  | 'welcome'
  | 'choosing'
  | 'open'
  | 'leaving'
  | 'unconfirmed'
  | 'logoutFailed'
  | 'signedOut';
export interface SessionState {
  phase: Phase;
  person: Person | null;
  generation: number;
  openedByCheck: number;
  message: string | undefined;
  refusalReason: string | undefined;
}

function signInResult() {
  const url = new URL(window.location.href);
  const result = url.searchParams.get('sign_in');
  if (result === null) {
    return undefined;
  }
  url.searchParams.delete('sign_in');
  window.history.replaceState(window.history.state, '', url);
  switch (result) {
    case 'not_allowed':
      return 'This account doesn’t have access. Ask your administrator.';
    case 'unavailable':
      return 'Sign-in isn’t working right now. Try again later.';
    case 'failed':
      return 'Sign-in failed. Try again.';
    default:
      return undefined;
  }
}

function mayChooseHere(session: Session): boolean {
  return (
    session.sign_in_chooser === true &&
    window.location.pathname === signInAddress
  );
}

export class TabSession {
  private readonly checks = new QueryClient();
  private state: SessionState = {
    phase: 'checking',
    person: null,
    generation: 0,
    openedByCheck: 0,
    message: undefined,
    refusalReason: undefined,
  };
  private deadline: number | undefined;
  private signingOut: string | undefined;
  private notify: (() => void) | undefined;
  private revision = 0;
  private entering = true;
  private startAtHome = false;
  private inactive = false;
  private logoutReported = false;
  private channel: BroadcastChannel | undefined;
  readonly snapshot = (): SessionState => this.state;

  readonly retry = (): void => {
    if (this.state.phase === 'logoutFailed' && this.signingOut !== undefined) {
      this.signOut();
    } else {
      this.check(
        this.state.phase === 'welcome' || this.state.phase === 'signedOut'
          ? stillOut.get(this.state.message)
          : undefined,
      );
    }
  };
  readonly signOut = (): void => {
    const tag = this.state.person?.account_tag ?? this.signingOut;
    if (tag === undefined || this.state.phase === 'leaving') {
      return;
    }
    const firstAttempt = this.signingOut === undefined;
    this.signingOut = tag;
    this.discard();
    const attempt = this.revision;
    if (firstAttempt) {
      this.channel?.postMessage('leaving');
    }
    void signOutApiSessionLogoutPost({
      headers: {'X-Document-Account': tag},
      fetch: fetchWithin(logoutDeadlineMs, {statuses: [204]}),
      throwOnError: true,
    })
      .then(() => {
        if (attempt === this.revision) {
          this.signingOut = undefined;
          this.update({phase: 'signedOut'});
          this.channel?.postMessage('signedOut');
        }
      })
      .catch((error: unknown) => {
        if (attempt !== this.revision) {
          return;
        }
        this.update({phase: 'logoutFailed'});
        if (firstAttempt) {
          this.channel?.postMessage('logoutFailed');
        }
        if (!firstAttempt && failureOf(error).kind === 'cancelled') {
          this.signingOut = undefined;
          this.check();
        }
      });
  };

  readonly subscribe = (onChange: () => void): (() => void) => {
    this.notify = onChange;
    this.state = {...this.state, message: this.state.message ?? signInResult()};
    this.channel =
      typeof BroadcastChannel === 'undefined'
        ? undefined
        : new BroadcastChannel('document-session');
    const cover = () => {
      if (this.state.person) {
        this.inactive = true;
        lockWork();
      }
    };
    const returned = () => {
      this.inactive = false;
      if (this.state.phase === 'open' && !this.state.person) {
        return;
      }
      if (
        this.state.phase === 'unconfirmed' ||
        this.state.phase === 'leaving' ||
        this.state.phase === 'logoutFailed'
      ) {
        return;
      }
      this.check();
    };
    function visible() {
      if (document.visibilityState === 'visible') {
        returned();
      } else {
        cover();
      }
    }
    function restored(event: PageTransitionEvent) {
      if (event.persisted) {
        returned();
      }
    }
    const dropped = () => {
      if (this.inactive) {
        returned();
      }
    };
    window.addEventListener('blur', cover);
    window.addEventListener('pagehide', cover);
    window.addEventListener('focus', returned);
    window.addEventListener('pageshow', restored);
    window.addEventListener('drop', dropped);
    document.addEventListener('visibilitychange', visible);
    this.channel?.addEventListener(
      'message',
      (event: MessageEvent<unknown>) => {
        if (event.data !== 'changed') {
          this.siblingLogout(event.data);
        } else if (!this.inactive) {
          returned();
        } else if (this.state.phase === 'open') {
          this.check();
        }
      },
    );
    this.check();
    return () => {
      this.revision += 1;
      this.checks.clear();
      window.clearTimeout(this.deadline);
      releaseWork();
      window.removeEventListener('blur', cover);
      window.removeEventListener('pagehide', cover);
      window.removeEventListener('focus', returned);
      window.removeEventListener('pageshow', restored);
      window.removeEventListener('drop', dropped);
      document.removeEventListener('visibilitychange', visible);
      this.channel?.close();
    };
  };

  private siblingLogout(signal: unknown) {
    if (this.signingOut !== undefined) {
      return;
    }
    if (signal === 'leaving' && this.state.phase !== 'leaving') {
      this.discard();
      this.deadline = window.setTimeout(() => {
        this.update({phase: 'unconfirmed'});
      }, logoutDeadlineMs);
    } else if (signal === 'signedOut' && this.state.phase !== 'unconfirmed') {
      window.clearTimeout(this.deadline);
      this.logoutReported = true;
      this.check();
    } else if (signal === 'logoutFailed' && this.state.phase === 'leaving') {
      window.clearTimeout(this.deadline);
      this.update({phase: 'unconfirmed'});
    }
  }

  private update(change: Partial<SessionState>) {
    this.state = {...this.state, ...change};
    this.notify?.();
  }

  private interrupt(reason: 'changed' | 'uncertain' | 'ended') {
    if (reason === 'uncertain') {
      this.check();
      return;
    }
    if (reason === 'changed') {
      this.discard('checking');
      this.check();
      return;
    }
    if (this.state.person) {
      this.discard('welcome');
    }
  }

  private async verifyDownload(signal: AbortSignal, unconfirmed: () => void) {
    try {
      const {data} = await getSessionApiSessionGet({
        signal,
        throwOnError: true,
      });
      if (signal.aborted) {
        return false;
      }
      if (
        data.sign_in &&
        data.person?.account_tag === this.state.person?.account_tag
      ) {
        return true;
      }
      unconfirmed();
      this.verified(data);
    } catch {
      if (!signal.aborted) {
        unconfirmed();
        dropWaiting();
        this.update({phase: 'failed'});
      }
    }
    return false;
  }

  private verified(session: Session, note?: string) {
    if (!session.sign_in && session.person !== null) {
      throw new Error('Inconsistent session');
    }
    const clear = this.logoutReported && !session.person;
    this.logoutReported = false;
    if (clear) {
      this.discard();
    }
    const choosing = mayChooseHere(session);
    if (session.sign_in && !session.person) {
      this.foundNobody(note, choosing);
      return;
    }
    if (choosing) {
      this.startAtHome = true;
    }
    this.resume(session.person);
  }

  private foundNobody(note: string | undefined, choosing: boolean) {
    if (this.state.person) {
      this.discard('welcome');
    } else {
      this.update({
        ...(this.state.phase !== 'signedOut' && {
          phase: choosing ? ('choosing' as const) : ('welcome' as const),
        }),
        ...(note !== undefined && {message: note}),
      });
    }
  }

  private leaveWork() {
    if (this.state.person) {
      this.discard('checking');
    }
  }

  private resume(person: Person | null) {
    const changed = person?.account_tag !== this.state.person?.account_tag;
    if (changed) {
      this.leaveWork();
    }
    const sameAccountLeftBehind = this.inactive && !changed;
    if (sameAccountLeftBehind) {
      return;
    }
    if (this.startAtHome) {
      window.history.replaceState(null, '', '/');
      this.startAtHome = false;
    }
    openWork(
      person?.account_tag,
      (reason) => this.interrupt(reason),
      (signal, unconfirmed) => this.verifyDownload(signal, unconfirmed),
    );
    this.update({
      phase: 'open',
      person,
      generation: this.state.generation + Number(changed),
      openedByCheck: this.revision,
      message: undefined,
      refusalReason: undefined,
    });
  }

  private check(note?: string) {
    this.revision += 1;
    const attempt = this.revision;
    lockWork();
    const staysShown = ['open', 'welcome', 'choosing', 'signedOut'];
    if (!staysShown.includes(this.state.phase)) {
      this.update({phase: 'checking'});
    }
    this.checks.clear();
    void this.checks
      .query({
        ...getSessionApiSessionGetOptions(),
        retry: false,
        networkMode: 'always',
      })
      .then((session) => {
        if (attempt !== this.revision) {
          return;
        }
        this.verified(session, note);
        const first = this.entering;
        this.entering = false;
        if (
          first &&
          session.sign_in &&
          (session.person || this.state.message !== undefined)
        ) {
          this.channel?.postMessage('changed');
        }
      })
      .catch((error: unknown) => {
        if (attempt === this.revision) {
          dropWaiting();
          const failure = failureOf(error);
          this.update({
            phase: 'failed',
            refusalReason:
              failure.kind === 'refused' ? failure.message : undefined,
          });
        }
      });
  }

  private discard(phase: 'leaving' | 'checking' | 'welcome' = 'leaving') {
    this.revision += 1;
    if (phase !== 'checking') {
      forgetCleared();
    } else if (this.state.person) {
      noteAccountChange();
    }
    endWork();
    this.checks.clear();
    if (phase === 'welcome') {
      this.startAtHome = true;
      window.history.replaceState(null, '', '/');
    }
    this.update({
      phase,
      generation: this.state.generation + 1,
      person: null,
      message: phase === 'welcome' ? ended : undefined,
    });
  }
}
