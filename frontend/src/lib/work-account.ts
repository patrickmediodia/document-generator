/* Binds private requests to the work open in this tab. */
import {ApiFailure, failureOf} from './api-failure';

interface Work {
  tag: string | undefined;
  interrupt: (reason: 'ended' | 'changed' | 'uncertain') => void;
  verify: (signal: AbortSignal, unconfirmed: () => void) => Promise<boolean>;
  controller: AbortController;
}

let current: Work | undefined;
let gate: 'open' | 'wait' | 'drop' = 'open';
const heldRequests = new Set<(goesOn: boolean) => void>();

function setGate(next: typeof gate) {
  gate = next;
  // Told now: by the time one runs, another account may have opened.
  for (const release of heldRequests) {
    release(next === 'open');
  }
  heldRequests.clear();
}

export function lockWork(): void {
  gate = 'wait';
}

export function dropWaiting(): void {
  setGate('drop');
}

export function endWork(): void {
  current?.controller.abort();
  current = undefined;
  dropWaiting();
}

export function openWork(
  tag: string | undefined,
  interrupt: Work['interrupt'],
  verify: Work['verify'],
): void {
  if (current && current.tag !== tag) {
    endWork();
  }
  const controller = current?.controller ?? new AbortController();
  current = {tag, interrupt, verify, controller};
  setGate('open');
}

export function releaseWork(): void {
  endWork();
  gate = 'open';
}

async function untilOpen(signal: AbortSignal): Promise<void> {
  if (gate === 'open') {
    return;
  }
  const goesOn =
    gate === 'wait' &&
    current !== undefined &&
    !signal.aborted &&
    (await new Promise<boolean>((resolve) => {
      heldRequests.add(resolve);
      signal.addEventListener('abort', () => resolve(false), {once: true});
    }));
  if (!goesOn) {
    throw new ApiFailure({kind: 'cancelled'});
  }
  await untilOpen(signal);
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
  async function verify(bound: Work, signal: AbortSignal) {
    await untilOpen(signal);
    const same = await bound.verify(signal, unconfirmed);
    // Nothing is claimed while the tab is locked.
    await untilOpen(signal);
    return same;
  }
  return {
    signal: work ? AbortSignal.any([cancel, work.controller.signal]) : cancel,
    recheck: () => work?.interrupt('uncertain'),
    verify:
      work?.tag === undefined
        ? undefined
        : async (signal) => verify(work, signal),
  };
}

export async function bindWork(request: Request): Promise<Work | undefined> {
  if (new URL(request.url).pathname.startsWith('/api/session')) {
    return undefined;
  }
  await untilOpen(request.signal);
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
