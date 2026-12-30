/* Binds private requests to the work open in this tab. */
import {ApiFailure, failureOf} from './api-failure';

interface Work {
  tag: string | undefined;
  interrupt: (reason: 'ended' | 'changed' | 'uncertain') => void;
  verify: (signal: AbortSignal, unconfirmed: () => void) => Promise<boolean>;
  controller: AbortController;
}

let current: Work | null | undefined;

export function lockWork(): void {
  current?.controller.abort();
  current = null;
}

export function openWork(
  tag: string | undefined,
  interrupt: Work['interrupt'],
  verify: Work['verify'],
): void {
  lockWork();
  current = {tag, interrupt, verify, controller: new AbortController()};
}

export interface DownloadWork {
  signal: AbortSignal;
  verify: ((signal: AbortSignal) => Promise<boolean>) | undefined;
  recheck?: () => void;
}

export function downloadWork(
  cancel: AbortSignal,
  unconfirmed: () => void,
): DownloadWork {
  const work = current;
  if (work === null) {
    return {signal: AbortSignal.abort(), verify: undefined};
  }
  return {
    signal: work ? AbortSignal.any([cancel, work.controller.signal]) : cancel,
    recheck: () => work?.interrupt('uncertain'),
    verify:
      work?.tag === undefined
        ? undefined
        : (signal) => work.verify(signal, unconfirmed),
  };
}

export function releaseWork(): void {
  lockWork();
  current = undefined;
}

export function bindWork(request: Request): Work | undefined {
  if (new URL(request.url).pathname.startsWith('/api/session')) {
    return undefined;
  }
  if (current === null) {
    throw new ApiFailure({kind: 'cancelled'});
  }
  if (current?.tag !== undefined) {
    request.headers.set('X-Document-Account', current.tag);
  }
  return current;
}

function changedAccount(error: unknown) {
  const failure = failureOf(error);
  return (
    failure.kind === 'refused' &&
    failure.status === 403 &&
    failure.code === 'account_changed'
  );
}

export function requestFailure(
  work: Work | undefined,
  request: Request,
  error: unknown,
): ApiFailure {
  if (request.signal.aborted || work?.controller.signal.aborted === true) {
    return new ApiFailure({kind: 'cancelled'});
  }
  if (changedAccount(error)) {
    work?.interrupt('changed');
    return new ApiFailure({kind: 'cancelled'});
  }
  return error instanceof ApiFailure
    ? error
    : new ApiFailure({kind: 'unanswered'});
}
