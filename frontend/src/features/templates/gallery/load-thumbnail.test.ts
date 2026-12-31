// @vitest-environment jsdom
/* Ensures that only a bounded, current page can reach the canvas. */
import {Blob} from 'node:buffer';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {idOf, refusal} from '@/lib/api-answers.test-helper';
import {serveApi} from '@/lib/api-server.test-helper';

import {loadThumbnail} from './load-thumbnail';

const id = idOf('Offer');
const bitmap = {width: 512, height: 256, close: vi.fn<() => void>()};
const decode = vi.fn<() => Promise<ImageBitmap>>().mockResolvedValue(bitmap);

beforeEach(() => {
  vi.stubGlobal('Blob', Blob);
  vi.stubGlobal('createImageBitmap', decode);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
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

test('discards dimensions that disagree with the PNG header', async () => {
  serveApi((_path, request) =>
    request.headers.has('x-preview-check') ? check() : file(png(512, 255)),
  );
  await expect(
    loadThumbnail(id, new AbortController().signal, () => undefined),
  ).rejects.toThrow('Invalid thumbnail dimensions');
  expect(bitmap.close).toHaveBeenCalledOnce();
});
