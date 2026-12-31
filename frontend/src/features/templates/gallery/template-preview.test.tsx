// @vitest-environment jsdom
/* Checks that only the selected blank document reaches the reader. */
import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import type {openPdf as openDocument} from '@/components/pdf-viewer/adapter';
import type {SentRequest} from '@/lib/api-server.test-helper';
import {later, listOf, refusal, summary} from '@/lib/api-answers.test-helper';
import {renderGallery, resetPage} from '../gallery.test-helper';

afterEach(resetPage);

const offer = summary('Offer');
const invoice = summary('Invoice');

async function preview(name: string) {
  fireEvent.click(await screen.findByRole('link', {name}));
}

function pdf(body: string, tag = '"current"', length = body.length) {
  return new Response(body, {
    headers: {
      etag: tag,
      'content-length': String(length),
      'content-type': 'application/pdf',
    },
  });
}

test.each([
  ['busy', () => refusal(503, 'Busy', 'server_busy')],
  ['missing', () => refusal(404, 'Gone', 'template_not_found')],
  ['offline', () => Response.error()],
  ['empty', () => pdf('')],
  ['wrong type', () => new Response('%PDF-1.4')],
  ['weak validator', () => pdf('%PDF-1.7', 'W/"tag"')],
  ['wrong length', () => pdf('%PDF-1.7', '"tag"', 5)],
  ['wrong signature', () => pdf('invalid')],
] as const)(
  'reports a %s PDF until a manual retry',
  async (_reason, respond) => {
    const retry = later();
    let attempts = 0;
    const gallery = renderGallery((request) => {
      if (request === 'GET /api/templates') {
        return listOf(offer);
      }
      attempts += 1;
      return attempts === 1 ? respond() : retry.answer;
    });
    await preview('Offer');
    expect((await screen.findByRole('alert')).textContent).toBe(
      'Preview unavailable. You can still open the form.',
    );
    expect(attempts).toBe(1);
    fireEvent.click(screen.getByRole('button', {name: 'Try again'}));
    await gallery.requests();
    expect(attempts).toBe(2);
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.getByText('Loading the preview…')).toBeDefined();
    retry.send(respond());
    await screen.findByRole('alert');
    expect(attempts).toBe(2);
  },
);

test('cancels a closed request and drops its late refusal', async () => {
  const first = later();
  const second = later();
  const gallery = renderGallery((request) => {
    if (request === 'GET /api/templates') {
      return listOf(offer, invoice);
    }
    return request.includes(offer.id) ? first.answer : second.answer;
  });
  await preview('Offer');
  const sent = (await gallery.requests()).at(-1);
  expect(sent?.path).toBe(`/api/templates/${offer.id}/preview`);
  fireEvent.click(screen.getByRole('button', {name: 'Close'}));
  expect(sent?.signal.aborted).toBe(true);
  await preview('Invoice');
  const next = (await gallery.requests()).at(-1);
  expect(next?.path).toBe(`/api/templates/${invoice.id}/preview`);
  act(() => first.send(Response.error()));
  await gallery.requests();
  expect(screen.queryByRole('alert')).toBeNull();
  gallery.unmount();
  expect(next?.signal.aborted).toBe(true);
  second.send(Response.error());
});

const openPdf = vi.hoisted(() => vi.fn<typeof openDocument>());
vi.mock(import('@/components/pdf-viewer/adapter'), () => ({openPdf}));

async function expectBlankRead(sent: SentRequest | undefined) {
  expect(sent?.method).toBe('GET');
  expect(sent?.path).toBe(`/api/templates/${offer.id}/preview`);
  await expect(sent?.text()).resolves.toBe('');
}

async function checkPending() {
  openPdf.mockResolvedValueOnce([
    {
      ratio: 1.4,
      draw: async (host) => {
        host.textContent = 'Private preview';
        await Promise.resolve();
      },
    },
  ]);
  const check = later();
  const gallery = renderGallery((request, sent) => {
    if (request === 'GET /api/templates') {
      return listOf(offer);
    }
    return sent.headers.has('X-Preview-Check') ? check.answer : pdf('%PDF-1.7');
  });
  await preview('Offer');
  await waitFor(async () => expect(await gallery.requests()).toHaveLength(3));
  const [, file, probe] = await gallery.requests();
  await expectBlankRead(file);
  await expectBlankRead(probe);
  expect(Object.fromEntries(file?.headers ?? [])).toStrictEqual({
    'x-preview': '1',
  });
  expect(Object.fromEntries(probe?.headers ?? [])).toStrictEqual({
    'x-preview': '1',
    'x-preview-check': '"current"',
  });
  expect(screen.queryByRole('region', {name: 'Preview'})).toBeNull();
  return {gallery, check, probe};
}

test('reveals the reader only after a matching display check', async () => {
  const {gallery, check} = await checkPending();
  check.send(new Response(null, {status: 204}));
  expect(
    (await screen.findByRole('region', {name: 'Preview'})).textContent,
  ).toBe('Private preview');
  expect(await gallery.requests()).toHaveLength(3);
});

test.each([403, 409, 200])(
  'discards the reader if the display check returns %i',
  async (status) => {
    const {check, gallery} = await checkPending();
    check.send(new Response('Unexpected', {status}));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(screen.queryByText('Private preview')).toBeNull();
    expect(openPdf.mock.calls.at(-1)?.[1].aborted).toBe(true);
    expect(await gallery.requests()).toHaveLength(3);
  },
);

test.each(['blur', 'pagehide', 'pageshow'])(
  'clears pending work on %s without replay',
  async (type) => {
    const {check, gallery, probe} = await checkPending();
    fireEvent(window, new PageTransitionEvent(type, {persisted: true}));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(probe?.signal.aborted).toBe(true);
    check.send(new Response(null, {status: 204}));
    fireEvent.focus(window);
    expect(await gallery.requests()).toHaveLength(3);
    expect(screen.queryByText('Private preview')).toBeNull();
  },
);

test('clears a visible reader when the page becomes hidden', async () => {
  const {check} = await checkPending();
  check.send(new Response(null, {status: 204}));
  await screen.findByRole('region', {name: 'Preview'});
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
  fireEvent(document, new Event('visibilitychange'));
  hidden.mockRestore();
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.queryByText('Private preview')).toBeNull();
  expect(openPdf.mock.calls.at(-1)?.[1].aborted).toBe(true);
});
