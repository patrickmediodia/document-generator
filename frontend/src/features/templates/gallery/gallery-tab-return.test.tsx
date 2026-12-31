// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {later, listOf, refusal, summary} from '@/lib/api-answers.test-helper';
import {
  chooseTable,
  hasFocus,
  renderGallery,
  resetPage,
} from '../gallery.test-helper';

afterEach(async () => {
  await resetPage();
  vi.restoreAllMocks();
});

/** Lets an answer arrive, and the effects that follow it run. */
async function settle() {
  await new Promise<void>((resolve) => {
    setTimeout(resolve, 0);
  });
}

/** Hides or shows the tab, as the browser does. */
async function turnTab(state: DocumentVisibilityState) {
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state);
  await act(async () => {
    document.dispatchEvent(new Event('visibilitychange', {bubbles: true}));
    await settle();
  });
}

/** A gallery of one template, whose later lists come from the answer. */
async function openGallery() {
  function first() {
    return listOf(summary('Invoice'));
  }
  let answer: () => Response = first;
  function answerWith(next: () => Response) {
    answer = next;
  }
  const {requests} = renderGallery(() => answer());
  await screen.findByRole('link', {name: 'Invoice'});
  // The effect that follows the first list must not run after a test's focus.
  await act(settle);
  return {requests, answerWith};
}

test('loads the list again when the tab is shown again', async () => {
  const {requests, answerWith} = await openGallery();
  answerWith(() => listOf(summary('Offer'), summary('Invoice')));

  await turnTab('hidden');
  expect(await requests()).toHaveLength(1);
  await turnTab('visible');

  await expect(
    screen.findByRole('link', {name: 'Offer'}),
  ).resolves.toBeDefined();
  expect(screen.queryByText('Loading templates…')).toBeNull();
});

test('keeps the cards when the list cannot be loaded again', async () => {
  const {requests, answerWith} = await openGallery();
  answerWith(() => refusal(503, 'The store is busy.'));

  await turnTab('visible');

  expect(await requests()).toHaveLength(2);
  expect(screen.getByRole('link', {name: 'Invoice'})).toBeDefined();
  expect(screen.queryByText('The store is busy.')).toBeNull();
});

test('moves to the heading when the focused card has gone', async () => {
  const {answerWith} = await openGallery();
  screen.getByRole('link', {name: 'Invoice'}).focus();
  answerWith(() => listOf(summary('Offer')));

  await turnTab('visible');

  await screen.findByRole('link', {name: 'Offer'});
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true),
  );
});

test('leaves focus on a card that is still there', async () => {
  const {answerWith} = await openGallery();
  const card = screen.getByRole('link', {name: 'Invoice'});
  card.focus();
  answerWith(() => listOf(summary('Offer'), summary('Invoice')));

  await turnTab('visible');

  await screen.findByRole('link', {name: 'Offer'});
  expect(hasFocus(card)).toBe(true);
});

test('asks for nothing while a dialog is open over the gallery', async () => {
  const {requests} = await openGallery();
  chooseTable();
  fireEvent.click(
    screen.getByRole('button', {name: /^Fingerprint .* of Invoice$/u}),
  );
  await screen.findByRole('dialog', {name: 'Fingerprint of "Invoice"'});

  await turnTab('visible');

  expect(await requests()).toHaveLength(1);
});

test('joins a request for the list that is already running', async () => {
  const held = later();
  let asked = 0;
  const {requests} = renderGallery(async () => {
    asked += 1;
    return asked === 1 ? listOf(summary('Invoice')) : held.answer;
  });
  await screen.findByRole('link', {name: 'Invoice'});

  await turnTab('visible');
  await turnTab('hidden');
  await turnTab('visible');
  await turnTab('visible');

  const sent = await requests();
  expect(sent).toHaveLength(2);
  expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([false, false]);
  held.send(listOf(summary('Offer'), summary('Invoice')));
  await expect(
    screen.findByRole('link', {name: 'Offer'}),
  ).resolves.toBeDefined();
});

test('says why the list failed until a new answer comes', async () => {
  const held = later();
  let asked = 0;
  const {requests} = renderGallery(async () => {
    asked += 1;
    return asked === 1 ? refusal(503, 'The store is busy.') : held.answer;
  });
  await screen.findByText('The store is busy.');

  await turnTab('visible');

  expect(await requests()).toHaveLength(2);
  expect(screen.getByText('The store is busy.')).toBeDefined();
  expect(screen.queryByText('Loading templates…')).toBeNull();
  held.send(listOf(summary('Invoice')));
  await expect(
    screen.findByRole('link', {name: 'Invoice'}),
  ).resolves.toBeDefined();
});
