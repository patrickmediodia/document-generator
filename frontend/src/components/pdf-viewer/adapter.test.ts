// @vitest-environment jsdom
// Checks cancellation while the PDF.js adapter waits for its stylesheet.
import {afterEach, expect, test, vi} from 'vitest';
import {openPdf} from './adapter';

vi.hoisted(() => {
  vi.stubGlobal('DOMMatrix', vi.fn<() => void>());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function attempt() {
  const controller = new AbortController();
  const fail = vi.fn<() => void>();
  const pages = openPdf(new Uint8Array([1]), controller.signal, fail);
  return {controller, pages, fail};
}

async function cancel(reader: ReturnType<typeof attempt>) {
  reader.controller.abort();
  const pending = new Promise<void>((resolve) => {
    setTimeout(resolve, 0);
  });
  await expect(Promise.race([reader.pages, pending])).rejects.toBe(
    reader.controller.signal.reason,
  );
  expect(reader.fail).not.toHaveBeenCalled();
}

test('releases cancelled opens while a live reader waits for its stylesheet', async () => {
  const started = new Error('Worker started');
  function start() {
    throw started;
  }
  const worker = vi.fn<() => void>(start);
  vi.stubGlobal('Worker', worker);
  const links = document.getElementsByTagName('link');
  const first = attempt();
  const abandoned = links.item(0);
  await cancel(first);
  expect(links).toHaveLength(0);
  const second = attempt();
  const live = attempt();
  await cancel(second);
  expect(links).toHaveLength(1);
  abandoned?.dispatchEvent(new Event('error'));
  expect(worker).not.toHaveBeenCalled();
  links.item(0)?.dispatchEvent(new Event('load'));
  await expect(live.pages).rejects.toBe(started);
  expect(worker).toHaveBeenCalledTimes(1);
  expect(live.fail).not.toHaveBeenCalled();
  live.controller.abort();
});
