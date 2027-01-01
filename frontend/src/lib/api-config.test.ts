// @vitest-environment jsdom
/* Checks what counts as an answer. */
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {listTemplates} from '@/api/sdk.gen';

import {TransportFailure} from './api-config';
import {endWork, lockWork, openWork, releaseWork} from './work-account';

import {serveApi} from './api-server.test-helper';
import {ended} from './ended.test-helper';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

// No server can answer despite an abort, so this stands in for `fetch` itself.
function sendIgnoringAbort(signal: AbortSignal) {
  let answer!: (response: Response) => void;
  const held = new Promise<Response>((resolve) => {
    answer = resolve;
  });
  vi.stubGlobal('fetch', () => held);
  const result = ended(listTemplates({signal, throwOnError: true}));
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

async function askForList() {
  return ended(listTemplates({throwOnError: true}));
}

test.each([
  ['HTML', () => new Response('<p>', {headers: {'content-type': 'text/html'}})],
  ['text', () => new Response('ok', {headers: {'content-type': 'text/plain'}})],
  ['bytes of no kind', () => new Response(new Uint8Array([1]))],
  ['nothing', () => new Response('', {headers: {'content-length': '0'}})],
  ['JSON of the wrong shape', () => Response.json({})],
  ['a status without content', () => new Response(null, {status: 204})],
])('never reads a success that is %s', async (_name, answer) => {
  vi.useRealTimers();
  serveApi(answer);

  await expect(askForList()).resolves.toStrictEqual({
    kind: 'unanswered',
  });
});

test('has no usable answer when reading it fails', async () => {
  vi.useRealTimers();
  const broken = new ReadableStream({
    start(stream) {
      stream.error(new Error('The answer did not all arrive.'));
    },
  });
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(broken)));

  await expect(askForList()).resolves.toStrictEqual({kind: 'unanswered'});
});

test('keeps a refusal whose other name is not one', async () => {
  vi.useRealTimers();
  const body = {code: 'x', message: 'Why.', same_name: {id: 'no UUID'}};
  serveApi(() => Response.json(body, {status: 409}));

  await expect(askForList()).resolves.toStrictEqual({
    kind: 'refused',
    status: 409,
    code: 'x',
    message: 'Why.',
  });
});

test('lets no request follow a redirect or use a cache', async () => {
  vi.useRealTimers();
  const sent = vi.fn<typeof fetch>(() =>
    Promise.resolve(Response.json({templates: []})),
  );
  vi.stubGlobal('fetch', sent);

  await listTemplates({throwOnError: true});

  expect(sent.mock.lastCall?.[1]).toMatchObject({
    cache: 'no-store',
    redirect: 'error',
  });
});

test('tells a lost network from an answer that it refuses', async () => {
  vi.useRealTimers();
  vi.stubGlobal('fetch', () => Promise.reject(new TypeError('offline')));
  await expect(listTemplates({throwOnError: true})).rejects.toBeInstanceOf(
    TransportFailure,
  );

  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({})));
  await expect(listTemplates({throwOnError: true})).rejects.not.toBeInstanceOf(
    TransportFailure,
  );
});

function openFor(tag: string) {
  openWork(
    tag,
    () => undefined,
    () => Promise.resolve(true),
  );
}

test.each([
  {held: 'sends a held read when the same account opens', tag: 'a', sends: 1},
  {held: 'drops a held read when another account opens', tag: 'b', sends: 0},
])('$held', async ({tag, sends}) => {
  const send = vi.fn<() => Promise<Response>>(() =>
    Promise.resolve(Response.json({templates: []})),
  );
  vi.stubGlobal('fetch', send);
  openFor('a');
  lockWork();

  const result = ended(listTemplates({throwOnError: true}));
  await vi.advanceTimersByTimeAsync(0);
  expect(send).not.toHaveBeenCalled();
  openFor(tag);

  await expect(result).resolves.toMatchObject({
    kind: sends === 1 ? 'ok' : 'cancelled',
  });
  expect(send).toHaveBeenCalledTimes(sends);
  releaseWork();
});

/** Fails as `fetch` does, once the signal aborts. */
async function cutOff(signal: AbortSignal) {
  await new Promise((resolve) => {
    signal.addEventListener('abort', resolve);
  });
  throw new DOMException('Aborted', 'AbortError');
}

test('repeats a read that the lock cut off', async () => {
  const send = vi
    .fn<() => Promise<Response>>()
    .mockReturnValueOnce(Promise.race<Response>([]))
    .mockResolvedValue(Response.json({templates: []}));
  vi.stubGlobal('fetch', (_request: Request, {signal}: {signal: AbortSignal}) =>
    Promise.race([send(), cutOff(signal)]),
  );
  openFor('a');

  const result = ended(listTemplates({throwOnError: true}));
  await vi.advanceTimersByTimeAsync(0);
  lockWork();
  await vi.advanceTimersByTimeAsync(0);
  openFor('a');

  await expect(result).resolves.toMatchObject({kind: 'ok'});
  expect(send).toHaveBeenCalledTimes(2);
  releaseWork();
});

test('drops a cut-off read when the session ends', async () => {
  const send = vi.fn<() => Promise<Response>>(() => Promise.race([]));
  vi.stubGlobal('fetch', (_request: Request, {signal}: {signal: AbortSignal}) =>
    Promise.race([send(), cutOff(signal)]),
  );
  openFor('a');

  const result = ended(listTemplates({throwOnError: true}));
  await vi.advanceTimersByTimeAsync(0);
  endWork();

  await expect(result).resolves.toMatchObject({kind: 'cancelled'});
  expect(send).toHaveBeenCalledTimes(1);
  releaseWork();
});
