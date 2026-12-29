/* Binds private requests to the work open in this tab. */
import {ApiFailure, failureOf} from './api-failure';

interface Work {
  tag: string | undefined;
  interrupt: (changed: boolean) => void;
  controller: AbortController;
}

// The generated client is shared by the whole tab. A null work item locks it.
let current: Work | null | undefined;

export function lockWork(): void {
  current?.controller.abort();
  current = null;
}

export function openWork(
  tag: string | undefined,
  interrupt: Work['interrupt'],
): void {
  lockWork();
  current = {tag, interrupt, controller: new AbortController()};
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
