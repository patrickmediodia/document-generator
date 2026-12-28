/*
 * Checks that an answer which `fetch` gives despite an abort does not count. No
 * server can bring that about, so these tests stand in for `fetch` itself.
 */
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {requestApi} from './request-api';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** A request whose `fetch` answers when told to, aborted or not. */
function sendIgnoringAbort(signal: AbortSignal) {
  let answer!: (response: Response) => void;
  const held = new Promise<Response>((resolve) => {
    answer = resolve;
  });
  vi.stubGlobal('fetch', () => held);
  const result = requestApi({
    url: '/api/templates',
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: () => Promise.resolve(null),
  });
  return {result, answer: () => answer(new Response())};
}

test('drops an answer that comes after the time limit', async () => {
  const {result, answer} = sendIgnoringAbort(new AbortController().signal);

  await vi.advanceTimersByTimeAsync(10_000);
  answer();

  await expect(result).resolves.toStrictEqual({kind: 'unanswered'});
});

test('drops an answer that comes after the caller has left', async () => {
  const leaving = new AbortController();
  const {result, answer} = sendIgnoringAbort(leaving.signal);

  leaving.abort();
  answer();

  await expect(result).resolves.toStrictEqual({kind: 'cancelled'});
});
