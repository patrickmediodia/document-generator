// @vitest-environment jsdom
/* Checks what counts as an answer. */
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {listTemplates} from '@/api/sdk.gen';

import {TransportFailure} from './api-config';
import {
  dropWaiting,
  endWork,
  lockWork,
  openWork,
  releaseWork,
} from './work-account';

import {serveApi} from './api-server.test-helper';
import {later} from './api-answers.test-helper';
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

/** A `fetch` that answers only when told, or fails once its signal aborts. */
function slowFetch() {
  const answer = later();
  const send = vi.fn<typeof fetch>(async (_request, init) => {
    const aborted = new Promise<never>((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => {
        reject(new DOMException('Aborted', 'AbortError'));
      });
    });
    return Promise.race([answer.answer, aborted]);
  });
  vi.stubGlobal('fetch', send);
  return {send, answer: () => answer.send(Response.json({templates: []}))};
}

test.each([
  {when: 'the same account opens', then: () => openFor('a'), sends: 1},
  {when: 'another account opens', then: () => openFor('b'), sends: 0},
  {when: 'the session ends', then: endWork, sends: 0},
  {when: 'the check fails', then: dropWaiting, sends: 0},
  {
    when: 'its caller leaves',
    then: (caller: AbortController) => caller.abort(),
    sends: 0,
  },
])('holds a request until $when', async ({then, sends}) => {
  const {send, answer} = slowFetch();
  openFor('a');
  lockWork();

  const caller = new AbortController();
  const result = ended(
    listTemplates({throwOnError: true, signal: caller.signal}),
  );
  await vi.advanceTimersByTimeAsync(0);
  expect(send).not.toHaveBeenCalled();
  then(caller);
  answer();

  await expect(result).resolves.toMatchObject({
    kind: sends === 1 ? 'ok' : 'cancelled',
  });
  expect(send).toHaveBeenCalledTimes(sends);
  releaseWork();
});

test('holds a request again when the tab is left before it goes', async () => {
  const {send} = slowFetch();
  openFor('a');
  lockWork();
  const result = ended(listTemplates({throwOnError: true}));
  await vi.advanceTimersByTimeAsync(0);

  openFor('a');
  lockWork();
  await vi.advanceTimersByTimeAsync(0);

  expect(send).not.toHaveBeenCalled();
  releaseWork();
  await result;
});

test.each([
  {name: 'a lock', then: lockWork, kind: 'ok'},
  {name: 'the end of the work', then: endWork, kind: 'cancelled'},
])('ends a request under way as $kind after $name', async ({then, kind}) => {
  const {answer} = slowFetch();
  openFor('a');

  const result = ended(listTemplates({throwOnError: true}));
  await vi.advanceTimersByTimeAsync(0);
  then();
  answer();

  await expect(result).resolves.toMatchObject({kind});
  releaseWork();
});
