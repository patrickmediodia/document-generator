// @vitest-environment jsdom
/*
 * Checks what counts as an answer. No server can give one despite an abort, so
 * those tests stand in for `fetch` itself.
 */
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {serveApi} from './api-server.test-helper';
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
    send: async (api, options) => api.listTemplates(options),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read: () => null,
  });
  return {result, answer: () => answer(Response.json({templates: []}))};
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

/** Asks with a reader that takes anything it is given. */
async function sendTakingAnything() {
  return requestApi({
    send: async (api, options) => api.listTemplates(options),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal: new AbortController().signal,
    read: () => 'read',
  });
}

test.each([
  ['HTML', () => new Response('<p>', {headers: {'content-type': 'text/html'}})],
  ['text', () => new Response('ok', {headers: {'content-type': 'text/plain'}})],
  ['bytes of no kind', () => new Response(new Uint8Array([1]))],
  ['nothing', () => new Response('', {headers: {'content-length': '0'}})],
  ['JSON of the wrong shape', () => Response.json({})],
])('never reads a success that is %s', async (_name, answer) => {
  vi.useRealTimers();
  serveApi(answer);

  await expect(sendTakingAnything()).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test('has no usable answer when reading it fails', async () => {
  vi.useRealTimers();
  serveApi(() => Response.json({templates: []}));

  await expect(
    requestApi({
      send: async (api, options) => api.listTemplates(options),
      expectedStatuses: [200],
      timeLimitMs: 10_000,
      signal: new AbortController().signal,
      read: () => Promise.reject(new Error('The file did not all arrive.')),
    }),
  ).resolves.toStrictEqual({kind: 'unanswered'});
});

test('keeps a refusal whose other name is not one', async () => {
  vi.useRealTimers();
  const body = {code: 'x', message: 'Why.', same_name: {id: 'no UUID'}};
  serveApi(() => Response.json(body, {status: 409}));

  await expect(sendTakingAnything()).resolves.toStrictEqual({
    kind: 'refused',
    status: 409,
    code: 'x',
    message: 'Why.',
  });
});
