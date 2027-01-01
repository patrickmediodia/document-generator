/* Binds private requests to the work open in this tab. */
import {ApiFailure, failureOf} from './api-failure';

interface Work {
  tag: string | undefined;
  interrupt: (reason: 'ended' | 'changed' | 'uncertain') => void;
  verify: (signal: AbortSignal, unconfirmed: () => void) => Promise<boolean>;
  controller: AbortController;
}

let current: Work | null | undefined;
let openTag: string | undefined;
const heldReads = new Set<() => void>();

export function isWorkLocked(): boolean {
  return current === null;
}

export function lockWork(): void {
  current?.controller.abort();
  current = null;
}

/** Lets held reads go on if they were made for this account. */
function resumeReads(tag: string | undefined) {
  openTag = tag;
  for (const resume of heldReads) {
    resume();
  }
  heldReads.clear();
}

export function openWork(
  tag: string | undefined,
  interrupt: Work['interrupt'],
  verify: Work['verify'],
): void {
  lockWork();
  current = {tag, interrupt, verify, controller: new AbortController()};
  resumeReads(tag);
}

/** Locks for good: the account's work is gone, so its reads are dropped. */
export function endWork(): void {
  lockWork();
  resumeReads(undefined);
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
  endWork();
  current = undefined;
}

/** Waits until a session opens, and drops a read meant for another account. */
async function heldRead(signal: AbortSignal) {
  const account = openTag;
  await new Promise<void>((resolve) => {
    heldReads.add(resolve);
    signal.addEventListener('abort', () => resolve(), {once: true});
  });
  if (openTag !== account) {
    throw new ApiFailure({kind: 'cancelled'});
  }
}

export async function bindWork(request: Request): Promise<Work | undefined> {
  if (new URL(request.url).pathname.startsWith('/api/session')) {
    return undefined;
  }
  // A locked session takes no writes, and reads wait for it to open.
  if (current === null && request.method === 'GET') {
    await heldRead(request.signal);
  }
  if (current === null) {
    throw new ApiFailure({kind: 'cancelled'});
  }
  if (current?.tag !== undefined) {
    request.headers.set('X-Document-Account', current.tag);
  }
  return current;
}

/** Whether only a lock stopped this read, so that it can be sent again. */
export function lockCutOff(work: Work | undefined, request: Request): boolean {
  return (
    request.method === 'GET' &&
    !request.signal.aborted &&
    work?.controller.signal.aborted === true &&
    work.tag === openTag
  );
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
