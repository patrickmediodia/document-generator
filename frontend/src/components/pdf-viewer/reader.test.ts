// @vitest-environment jsdom
// Checks that pending reader tasks release discarded documents.
import {queryObjects} from 'node:v8';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import type {openPdf, PageSource} from './adapter';
import {Reader} from './reader';

beforeEach(() => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>();
      disconnect = vi.fn<() => void>();
    },
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function deferred<T>() {
  let release: (value: T) => void = () => {
    throw new Error('Missing task');
  };
  const promise = new Promise<T>((resolve) => {
    release = resolve;
  });
  return {promise, release};
}

function mount(source: Promise<typeof openPdf>, id: number) {
  const reader = new Reader(document.createElement('div'), vi.fn<() => void>());
  const bytes = new Uint8Array([id]);
  const ready = vi.fn<() => void>();
  const failure = vi.fn<() => void>();
  const cancel = reader.load(source, bytes, {ready, failure});
  return {reader, cancel, ready, failure, ref: new WeakRef(bytes)};
}

async function collect() {
  // WeakRef targets survive the current turn. Node's queryObjects forces a full GC.
  await new Promise<void>((resolve) => {
    setTimeout(resolve, 0);
  });
  queryObjects(Reader);
}

test('releases cancelled documents while another reader waits for the same import', async () => {
  const source = deferred<typeof openPdf>();
  const discarded = mount(source.promise, 1);
  const replaced = mount(source.promise, 2);
  const live = mount(source.promise, 3);
  discarded.reader.dispose();
  replaced.cancel();
  await collect();
  expect(discarded.ref.deref()).toBeUndefined();
  expect(replaced.ref.deref()).toBeUndefined();
  expect(live.ref.deref()).toStrictEqual(new Uint8Array([3]));
  const open = vi
    .fn<typeof openPdf>()
    .mockResolvedValue([{ratio: 1, draw: () => Promise.resolve()}]);
  source.release(open);
  await vi.waitFor(() => expect(live.ready).toHaveBeenCalledTimes(1));
  expect(open).toHaveBeenCalledTimes(1);
  expect(open.mock.calls[0]?.[0]).toStrictEqual(new Uint8Array([3]));
  expect(discarded.failure).not.toHaveBeenCalled();
  expect(replaced.failure).not.toHaveBeenCalled();
  live.reader.dispose();
  replaced.reader.dispose();
});

test('ignores a late import error after replacement and disposal', async () => {
  const source = Promise.reject<typeof openPdf>(new Error('Missing adapter'));
  const disposed = mount(source, 1);
  const replaced = mount(source, 2);
  const live = mount(source, 3);
  disposed.reader.dispose();
  replaced.cancel();
  await vi.waitFor(() => expect(live.failure).toHaveBeenCalledTimes(1));
  expect(disposed.failure).not.toHaveBeenCalled();
  expect(replaced.failure).not.toHaveBeenCalled();
  live.reader.dispose();
  replaced.reader.dispose();
});

async function disposeDuring(open: typeof openPdf, started: Promise<void>) {
  const {reader} = mount(Promise.resolve(open), 1);
  await started;
  reader.dispose();
  return new WeakRef(reader);
}

test('releases disposed readers while opening and drawing are stalled', async () => {
  const pages = deferred<PageSource[]>();
  const opening = deferred<undefined>();
  const drawing = deferred<undefined>();
  const drawn = deferred<undefined>();
  const first = await disposeDuring(() => {
    opening.release(undefined);
    return pages.promise;
  }, opening.promise);
  const second = await disposeDuring(
    () =>
      Promise.resolve([
        {
          ratio: 1,
          draw: () => {
            drawing.release(undefined);
            return drawn.promise;
          },
        },
      ]),
    drawing.promise,
  );
  await collect();
  expect(first.deref()).toBeUndefined();
  expect(second.deref()).toBeUndefined();
  pages.release([]);
  drawn.release(undefined);
});

test('a new load supersedes the pending import on the same reader', async () => {
  const source = deferred<typeof openPdf>();
  const previous = mount(source.promise, 1);
  const ready = vi.fn<() => void>();
  const failure = vi.fn<() => void>();
  const open = vi
    .fn<typeof openPdf>()
    .mockResolvedValue([{ratio: 1, draw: () => Promise.resolve()}]);
  previous.reader.load(source.promise, new Uint8Array([2]), {ready, failure});
  source.release(open);
  await vi.waitFor(() => expect(ready).toHaveBeenCalledTimes(1));
  expect(open).toHaveBeenCalledTimes(1);
  expect(open.mock.calls[0]?.[0]).toStrictEqual(new Uint8Array([2]));
  expect(previous.ready).not.toHaveBeenCalled();
  expect(previous.failure).not.toHaveBeenCalled();
  expect(failure).not.toHaveBeenCalled();
  previous.reader.dispose();
});
