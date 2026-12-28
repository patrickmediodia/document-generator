// @vitest-environment jsdom

import {act, fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  goTo,
  renderApp,
  resetApp,
  templateId,
  text,
} from '@/features/form/form.test-helper';
import {
  later,
  noContent,
  refusal,
} from '@/features/templates/api-answers.test-helper';
import {recycleBinAddress} from '@/lib/addresses';

afterEach(resetApp);

const sha256 = 'ab'.repeat(32);
const uploadedAt = '2026-12-20T12:00:00Z';
const deleted = {
  id: templateId,
  name: 'Offer',
  deleted_at: '2026-12-21T12:00:00Z',
  days_left: 7,
  size: 1000,
  sha256,
};
const restored = {
  id: templateId,
  name: 'Offer',
  uploaded_at: uploadedAt,
  sha256,
  fields: [text('Name')],
  notices: [],
};

/**
 * Presses a button of the bin's page and leaves it, before its answer. The
 * gallery's list on the way out does not have the template yet.
 */
async function leaveWhileAsking(button: string) {
  const held = later();
  const page = renderApp(async (request) => {
    if (request === 'GET /api/recycle-bin') {
      return Response.json({templates: [deleted]});
    }
    if (request === 'GET /api/templates') {
      return Response.json({templates: []});
    }
    return held.answer;
  }, recycleBinAddress);
  fireEvent.click(await screen.findByRole('button', {name: button}));
  const confirm = screen.queryByRole('button', {name: 'Delete for good'});
  if (confirm) {
    fireEvent.click(confirm);
  }
  await page.requests();
  await goTo('#/');
  await screen.findByText('Add your first template');
  return {...page, send: held.send};
}

async function sentChange(requests: ReturnType<typeof renderApp>['requests']) {
  return (await requests()).filter(({method}) => method !== 'GET');
}

test('"Restore" finishes after the person has left the bin', async () => {
  const {requests, send} = await leaveWhileAsking('Restore Offer');

  const [sent] = await sentChange(requests);
  expect(sent?.signal.aborted).toBe(false);
  send(Response.json(restored));

  await expect(
    screen.findByRole('link', {name: 'Offer'}),
  ).resolves.toBeDefined();
});

test('"Delete for good" finishes after the person has left', async () => {
  const {requests, send} = await leaveWhileAsking('Delete for good: Offer');

  const [sent] = await sentChange(requests);
  expect(sent?.method).toBe('DELETE');
  expect(sent?.signal.aborted).toBe(false);
  await act(async () => {
    send(noContent());
    await Promise.resolve();
  });
  await requests();
});

test('a restore that fails after leaving is not announced', async () => {
  const {announce, requests, send} = await leaveWhileAsking('Restore Offer');

  send(refusal(503, 'The store is busy.'));
  await requests();

  expect(screen.queryByText('The store is busy.')).toBeNull();
  expect(
    announce.mock.calls.filter(([said]) => said.includes('busy')),
  ).toStrictEqual([]);
});
