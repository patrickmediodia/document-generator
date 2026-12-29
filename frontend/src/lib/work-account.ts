/* Binds private requests to the work open in this tab. */
import {ApiFailure, failureOf} from './api-failure';

interface Work {
  tag: string | undefined;
  interrupt: (changed: boolean) => void;
  verify: (signal: AbortSignal) => Promise<boolean>;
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

export function workVerifier(): Work['verify'] {
  const work = current;
  return async (signal) => {
    if (work !== current || !work) {
      return work === undefined && current === undefined;
    }
    return (
      work.tag === undefined ||
      work.verify(AbortSignal.any([signal, work.controller.signal]))
    );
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
    work?.interrupt(true);
    return new ApiFailure({kind: 'cancelled'});
  }
  return error instanceof ApiFailure
    ? error
    : new ApiFailure({kind: 'unanswered'});
}
