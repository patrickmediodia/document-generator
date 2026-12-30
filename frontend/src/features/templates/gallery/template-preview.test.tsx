// @vitest-environment jsdom
/* Checks that only the selected blank document reaches the reader. */
import {act, fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {later, listOf, refusal, summary} from '@/lib/api-answers.test-helper';
import {renderGallery, resetPage} from '../gallery.test-helper';

afterEach(resetPage);

const offer = summary('Offer');
const invoice = summary('Invoice');

async function preview(name: string) {
  fireEvent.click(await screen.findByRole('link', {name}));
}

function pdf(body: string) {
  return new Response(body, {headers: {'content-type': 'application/pdf'}});
}

test.each([
  ['busy', () => refusal(503, 'Busy', 'server_busy')],
  ['missing', () => refusal(404, 'Gone', 'template_not_found')],
  ['offline', () => Response.error()],
  ['empty', () => pdf('')],
  ['wrong type', () => new Response('%PDF-1.4')],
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
    expect(screen.getByText('Making the preview…')).toBeDefined();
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
  expect(sent?.path).toBe(`/api/templates/${offer.id}/pdfs`);
  fireEvent.click(screen.getByRole('button', {name: 'Close'}));
  expect(sent?.signal.aborted).toBe(true);
  await preview('Invoice');
  const next = (await gallery.requests()).at(-1);
  expect(next?.path).toBe(`/api/templates/${invoice.id}/pdfs`);
  act(() => first.send(Response.error()));
  await gallery.requests();
  expect(screen.queryByRole('alert')).toBeNull();
  gallery.unmount();
  expect(next?.signal.aborted).toBe(true);
  second.send(Response.error());
});
