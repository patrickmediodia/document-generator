// @vitest-environment jsdom
// Checks the reader's controls and document lifecycle.
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import {stubColorScheme} from '../color-scheme.test-helper';
import type {openPdf as openDocument} from './adapter';
import {PdfViewer} from './pdf-viewer';

beforeEach(() => {
  stubColorScheme(false);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>();
      disconnect = vi.fn<() => void>();
      unobserve = vi.fn<() => void>();
    },
  );
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test('keeps the zoom tools and scroll area accessible by keyboard', async () => {
  render(
    <PdfViewer
      bytes={null}
      onReady={vi.fn<() => void>()}
      onFailure={vi.fn<() => void>()}
    />,
  );
  expect(screen.getByRole('toolbar', {name: 'Preview controls'})).toBeDefined();
  const out = screen.getByRole('button', {name: 'Zoom out'});
  vi.spyOn(document.body, 'getBoundingClientRect').mockReturnValue(
    new DOMRect(0, 0, 320, 500),
  );
  vi.spyOn(HTMLElement.prototype, 'offsetParent', 'get').mockReturnValue(
    document.body,
  );
  await new Promise<void>((resolve) => {
    setTimeout(resolve, 0);
  });
  out.focus();
  fireEvent.keyDown(out, {key: 'ArrowRight', code: 'ArrowRight'});
  await waitFor(() =>
    expect(
      screen.getByRole('button', {name: 'Zoom in'}).matches(':focus'),
    ).toBe(true),
  );
  expect(screen.getByRole('button', {name: 'Fit to width'})).toBeDefined();
  expect(screen.getByRole('region', {name: 'Preview'}).tabIndex).toBe(0);
});

const openPdf = vi.hoisted(() => vi.fn<typeof openDocument>());
vi.mock(import('./adapter'), () => ({openPdf}));

function sample(text: string, count = 1) {
  return Array.from({length: count}, (_, index) => ({
    ratio: 1.5,
    draw: async (container: HTMLElement) => {
      container.textContent = `${text} ${index + 1}`;
      await Promise.resolve();
    },
  }));
}
test('opens a private copy and releases the page on unmount', async () => {
  const bytes = new Uint8Array([1, 2]);
  const ready = vi.fn<() => void>();
  openPdf.mockResolvedValueOnce(sample('Page'));
  const {unmount} = render(
    <PdfViewer bytes={bytes} onReady={ready} onFailure={vi.fn<() => void>()} />,
  );
  expect(await screen.findByText('Page 1')).toBeDefined();
  expect(screen.getByText('Page 1 of 1')).toBeDefined();
  expect(ready).toHaveBeenCalledTimes(1);
  const call = openPdf.mock.calls.at(-1);
  expect(call?.[0]).toStrictEqual(bytes);
  expect(call?.[0].buffer).not.toBe(bytes.buffer);
  unmount();
  expect(call?.[1].aborted).toBe(true);
});

function delayed() {
  let resolve: () => void = () => {
    throw new Error('Not initialized');
  };
  const promise = new Promise<void>((done) => {
    resolve = () => {
      done();
    };
  });
  return {promise, resolve};
}
function replacement() {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(200);
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(200);
  const pending = delayed();
  openPdf.mockResolvedValueOnce(sample('Old', 50));
  openPdf.mockResolvedValueOnce(
    sample('New', 4).map((page) => ({
      ...page,
      draw: async (container: HTMLElement) => {
        await pending.promise;
        await page.draw(container);
      },
    })),
  );
  return pending;
}
function read(region: HTMLElement, top: number) {
  region.scrollTop = top;
  fireEvent.scroll(region);
}
test('follows reading during replacement, clamps shorter files and keeps focus', async () => {
  const ready = vi.fn<() => void>();
  const failure = vi.fn<() => void>();
  function reader(id: number) {
    return (
      <PdfViewer
        bytes={new Uint8Array([id])}
        onReady={ready}
        onFailure={failure}
      />
    );
  }
  const pending = replacement();
  const {rerender} = render(reader(1));
  const region = screen.getByRole('region', {name: 'Preview'});
  region.focus();
  await screen.findByText('Old 1');
  read(region, 620);
  expect(await screen.findByText('Old 3')).toBeDefined();
  rerender(reader(2));
  read(region, 3100);
  expect(await screen.findByText('Old 11')).toBeDefined();
  expect(screen.queryByText('New 3')).toBeNull();
  pending.resolve();
  expect(await screen.findByText('New 4')).toBeDefined();
  expect(screen.getByText('Page 4 of 4')).toBeDefined();
  expect(region.matches(':focus')).toBe(true);
  expect(ready).toHaveBeenCalledTimes(2);
  expect(failure).not.toHaveBeenCalled();
});

test('preserves zoom as a fraction of fit width through replacement', async () => {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(200);
  const widths: number[] = [];
  const page = {
    ratio: 1.5,
    draw: async (element: HTMLDivElement, width: number) => {
      widths.push(width);
      await sample('Zoomed')[0]?.draw(element);
    },
  };
  openPdf.mockResolvedValueOnce([page]).mockResolvedValueOnce([page]);
  function reader() {
    return (
      <PdfViewer
        bytes={new Uint8Array([1])}
        onReady={vi.fn<() => void>()}
        onFailure={vi.fn<() => void>()}
      />
    );
  }
  const {rerender} = render(reader());
  await screen.findByText('Zoomed 1');
  fireEvent.click(screen.getByRole('button', {name: 'Zoom in'}));
  expect(widths.at(-1)).toBeGreaterThan(200);
  rerender(reader());
  await waitFor(() => expect(widths).toHaveLength(3));
  expect(widths[2]).toBe(widths[1]);
  fireEvent.click(screen.getByRole('button', {name: 'Fit to width'}));
  expect(widths.at(-1)).toBe(200);
  fireEvent.click(screen.getByRole('button', {name: 'Zoom out'}));
  expect(widths.at(-1)).toBeLessThan(200);
});

test('identifies the last page at the bottom even when the preceding page is partly visible', async () => {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(200);
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(360);
  openPdf.mockResolvedValueOnce(sample('Page', 3));
  render(
    <PdfViewer
      bytes={new Uint8Array([1])}
      onReady={vi.fn<() => void>()}
      onFailure={vi.fn<() => void>()}
    />,
  );
  await screen.findByText('Page 1 of 3');
  read(screen.getByRole('region', {name: 'Preview'}), 570);
  expect(screen.getByText('Page 3 of 3')).toBeDefined();
});
