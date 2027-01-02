// @vitest-environment jsdom
/* Ensures that only a bounded, current page can reach the canvas. */
import {Blob} from 'node:buffer';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {idOf, refusal} from '@/lib/api-answers.test-helper';
import {ended} from '@/lib/ended.test-helper';
import {serveApi} from '@/lib/api-server.test-helper';

import {loadThumbnail} from './load-thumbnail';

const id = idOf('Offer');
const bitmap = {width: 512, height: 256, close: vi.fn<() => void>()};
const decode = vi
  .fn<(file: Blob) => Promise<ImageBitmap>>()
  .mockResolvedValue(bitmap);

beforeEach(() => {
  vi.stubGlobal('Blob', Blob);
  vi.stubGlobal('createImageBitmap', decode);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  vi.restoreAllMocks();
});

function png(width = 512, height = 256, length = 128 * 1024) {
  const body = new Uint8Array(length);
  body.set([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82]);
  const view = new DataView(body.buffer);
  view.setUint32(16, width);
  view.setUint32(20, height);
  return body;
}

function file(body = png(), headers = {}) {
  return new Response(body, {
    headers: {
      'content-type': 'image/png',
      'content-length': String(body.length),
      etag: '"first"',
      ...headers,
    },
  });
}

function check() {
  return new Response(null, {status: 204});
}

test('allows both limits, then checks the same opaque tag once', async () => {
  const calls: (string | null)[] = [];
  serveApi((_path, request) => {
    calls.push(request.headers.get('x-preview-check'));
    return calls.length === 1 ? file() : check();
  });
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).resolves.toBe(bitmap);
  expect(calls).toStrictEqual([null, '"first"']);
});

test('decodes every byte of a thumbnail that arrives in two chunks', async () => {
  const body = png(512, 256, 64);
  body.set([1, 2, 3, 4], 60);
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(body.slice(0, 32));
      controller.enqueue(body.slice(32));
      controller.close();
    },
  });
  serveApi((_path, request) =>
    request.headers.has('x-preview-check')
      ? check()
      : new Response(stream, {headers: file(body).headers}),
  );

  await loadThumbnail(id, new AbortController().signal, () => undefined);

  const decoded = await decode.mock.calls[0]?.[0].arrayBuffer();
  expect(new Uint8Array(decoded ?? new ArrayBuffer(0))).toStrictEqual(body);
});

test.each([
  ['cancelled', (caller: AbortController) => caller.abort(), 0],
  ['unanswered', () => undefined, 10_000],
] as const)('stops a stalled body when %s', async (kind, leave, elapsedMs) => {
  vi.useFakeTimers();
  const cancel = vi.fn<() => void>();
  const stream = new ReadableStream<Uint8Array>({cancel});
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(stream)));
  const caller = new AbortController();
  const result = ended(loadThumbnail(id, caller.signal, () => undefined));
  await vi.advanceTimersByTimeAsync(0);
  leave(caller);
  await vi.advanceTimersByTimeAsync(elapsedMs);

  expect(cancel).toHaveBeenCalledOnce();
  await expect(result).resolves.toStrictEqual({kind});
});

test.each([
  ['oversized declaration', {headers: {'content-length': '131073'}}, 0],
  ['false length', {headers: {'content-length': '131072'}}, 2],
  ['refusal without length', {status: 409}, 2],
] as const)(
  'stops reading at the byte limit for %s',
  async (_reason, init, expectedReads) => {
    const cancel = vi.fn<() => void>();
    const chunks = [png(), new Uint8Array(1)];
    let reads = 0;
    const stream = new ReadableStream<Uint8Array>(
      {
        pull(controller) {
          const chunk = chunks[reads];
          reads += 1;
          if (chunk) {
            controller.enqueue(chunk);
          } else {
            controller.close();
          }
        },
        cancel,
      },
      {highWaterMark: 0},
    );
    vi.stubGlobal('fetch', () => Promise.resolve(new Response(stream, init)));

    await expect(
      loadThumbnail(id, new AbortController().signal, () => undefined),
    ).rejects.toThrow(Error);
    expect(reads).toBe(expectedReads);
    expect(cancel).toHaveBeenCalledOnce();
    expect(decode).not.toHaveBeenCalled();
  },
);

test.each([
  ['wrong media', () => file(png(), {'content-type': 'image/jpeg'})],
  ['wrong length', () => file(png(), {'content-length': '12'})],
  ['weak tag', () => file(png(), {etag: 'W/"tag"'})],
  ['encoded', () => file(png(), {'content-encoding': 'gzip'})],
  ['partial', () => file(png(), {'content-range': 'bytes 0-7/16'})],
  ['download', () => file(png(), {'content-disposition': 'attachment'})],
  ['wrong signature', () => file(new Uint8Array(32))],
  ['empty frame', () => file(png(0))],
  ['too wide', () => file(png(513))],
  ['too tall', () => file(png(1, 513))],
  ['too large', () => file(png(1, 1, 131073))],
  ['no body', check],
] as const)('rejects %s before decode', async (_reason, response) => {
  serveApi(() => response());
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).rejects.toThrow(Error);
  expect(decode).not.toHaveBeenCalled();
});

test.each([
  ['wrong status', () => file()],
  ['refused', () => refusal(403, 'No', 'request_not_allowed')],
  ['expired', () => refusal(401, 'No', 'sign_in_required')],
  ['gone', () => refusal(404, 'Gone')],
  ['unavailable', () => refusal(409, 'Gone', 'preview_unavailable')],
] as const)(
  'closes decoded pixels on %s at the final check',
  async (_reason, response) => {
    serveApi((_path, request) =>
      request.headers.has('x-preview-check') ? response() : file(),
    );
    await expect(
      loadThumbnail(id, new AbortController().signal, () => undefined),
    ).rejects.toThrow(Error);
    expect(bitmap.close).toHaveBeenCalledOnce();
  },
);

test('discards decoded pixels when the display check is pending', async () => {
  serveApi((_path, request) =>
    request.headers.has('x-preview-check')
      ? refusal(409, 'Waiting', 'preview_pending')
      : file(),
  );
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).resolves.toBe('pending');
  expect(bitmap.close).toHaveBeenCalledOnce();
});

test('discards dimensions that disagree with the PNG header', async () => {
  serveApi((_path, request) =>
    request.headers.has('x-preview-check') ? check() : file(png(512, 255)),
  );
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).rejects.toThrow('Invalid thumbnail dimensions');
  expect(bitmap.close).toHaveBeenCalledOnce();
});

function busy() {
  return refusal(503, 'Busy', 'server_busy');
}

function answerInTurn(...answers: (() => Response)[]) {
  const checks: (string | null)[] = [];
  serveApi((_path, request) => {
    checks.push(request.headers.get('x-preview-check'));
    const answer = answers[Math.min(checks.length, answers.length) - 1];
    return (answer ?? busy)();
  });
  return checks;
}

test.each([
  ['file', [busy, file, check], [null, null, '"first"']],
  [
    'display check',
    [file, busy, file, check],
    [null, '"first"', null, '"first"'],
  ],
] as const)(
  'starts again with a new file after a busy %s',
  async (_request, answers, sent) => {
    vi.useFakeTimers();
    const checks = answerInTurn(...answers);
    const result = loadThumbnail(
      id,
      new AbortController().signal,
      () => undefined,
    );
    await vi.advanceTimersByTimeAsync(1000);
    await expect(result).resolves.toBe(bitmap);
    expect(checks).toStrictEqual(sent);
  },
);

async function expectNextAfter(
  checks: readonly unknown[],
  waitMs: number,
  count: number,
) {
  await vi.advanceTimersByTimeAsync(waitMs - 1);
  expect(checks).toHaveLength(count - 1);
  await vi.advanceTimersByTimeAsync(1);
  expect(checks).toHaveLength(count);
}

test.each([
  ['shortest', 0, [500, 1000, 2000]],
  ['longest', 1, [1000, 2000, 4000]],
] as const)(
  'gives up after three retries with the %s growing waits',
  async (_length, random, [first, second, third]) => {
    vi.useFakeTimers();
    vi.spyOn(Math, 'random').mockReturnValue(random);
    const checks = answerInTurn(busy);
    const result = ended(
      loadThumbnail(id, new AbortController().signal, () => undefined),
    );
    await vi.advanceTimersByTimeAsync(0);
    await expectNextAfter(checks, first, 2);
    await expectNextAfter(checks, second, 3);
    await expectNextAfter(checks, third, 4);
    await expect(result).resolves.toMatchObject({code: 'server_busy'});
    await vi.advanceTimersByTimeAsync(60_000);
    expect(checks).toHaveLength(4);
  },
);

test('sends nothing more once cancelled while it waits', async () => {
  vi.useFakeTimers();
  const checks = answerInTurn(busy);
  const caller = new AbortController();
  const result = loadThumbnail(id, caller.signal, () => undefined).catch(
    (error: unknown) => error,
  );
  await vi.advanceTimersByTimeAsync(0);
  caller.abort();
  expect(await result).toMatchObject({name: 'AbortError'});
  expect(vi.getTimerCount()).toBe(0);
  expect(checks).toHaveLength(1);
});

test('does not retry another reason for no service', async () => {
  const checks = answerInTurn(() =>
    refusal(503, 'Gone', 'storage_unavailable'),
  );
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).rejects.toThrow(Error);
  expect(checks).toHaveLength(1);
});
