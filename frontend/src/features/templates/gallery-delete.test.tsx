// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {listOf, noAnswer, refusal, summary} from './api-answers.test-helper';
import {hasFocus, renderGallery, resetPage} from './gallery.test-helper';

afterEach(resetPage);

type Deletion = (init: RequestInit) => Response | Promise<Response>;

function deleted() {
  return new Response(null, {status: 204});
}

async function openDialog(deletion: Deletion) {
  const gallery = renderGallery((request, init) =>
    request.startsWith('DELETE') ? deletion(init) : listOf(summary('Invoice')),
  );
  const opener = await screen.findByRole('button', {name: 'Delete Invoice'});
  fireEvent.click(opener);
  await screen.findByRole('alertdialog', {name: 'Delete "Invoice"?'});
  return gallery;
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

// Where focus goes is left to the browser tests: jsdom has no layout.
test.each([
  {way: 'Cancel', leave: () => fireEvent.click(button('Cancel'))},
  {
    way: 'Escape',
    leave: () => fireEvent.keyDown(button('Cancel'), {key: 'Escape'}),
  },
])('changes nothing on $way', async ({leave}) => {
  const {fetch} = await openDialog(deleted);

  leave();

  await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull());
  expect(screen.getByRole('heading', {name: 'Invoice'})).toBeDefined();
  expect(fetch).toHaveBeenCalledTimes(1);
});

test.each([
  {answer: 'confirms', respond: deleted},
  {
    answer: 'no longer has it',
    respond: () => refusal(404, 'Gone.', 'template_not_found'),
  },
])('removes the card once the API $answer', async ({respond}) => {
  const {fetch, announce} = await openDialog(respond);

  fireEvent.click(button('Delete'));
  expect(screen.getByText('Delete "Invoice"?')).toBeDefined();

  await screen.findByText('Invoice deleted.');
  expect(screen.queryByRole('alertdialog')).toBeNull();
  expect(screen.queryByRole('heading', {name: 'Invoice'})).toBeNull();
  expect(
    screen.getByRole('heading', {name: 'Add your first template'}),
  ).toBeDefined();
  expect(fetch.mock.calls.at(-1)?.[0]).toBe('/api/templates/id%20of%20Invoice');
  // The message bar announces itself a moment after it appears.
  await waitFor(() =>
    expect(announce.mock.calls.at(-1)?.[0]).toContain('Invoice deleted.'),
  );
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true),
  );
});

test('stays open with the reason, and can try again', async () => {
  let failing = true;
  await openDialog(() =>
    failing ? refusal(503, 'The store is busy.') : deleted(),
  );
  fireEvent.click(button('Delete'));
  await screen.findByText('The store is busy.');
  expect(screen.getByText("Couldn't delete the template.")).toBeDefined();
  expect(screen.queryByText('Invoice deleted.')).toBeNull();

  failing = false;
  fireEvent.click(button('Delete'));

  await screen.findByText('Invoice deleted.');
});

test('holds still while deleting and gives up after ten seconds', async () => {
  const {fetch} = await openDialog(noAnswer);
  vi.useFakeTimers();

  fireEvent.click(button('Delete'));
  fireEvent.click(button('Deleting…'));
  fireEvent.click(button('Cancel'));
  fireEvent.keyDown(button('Cancel'), {key: 'Escape'});
  await act(() => vi.advanceTimersByTimeAsync(9999));

  expect(button('Deleting…').getAttribute('aria-disabled')).toBe('true');
  expect(button('Cancel').getAttribute('aria-disabled')).toBe('true');
  expect(fetch).toHaveBeenCalledTimes(2);

  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(screen.getByText("The app didn't respond. Try again.")).toBeDefined();
  expect(button('Delete')).toBeDefined();
  expect(screen.queryByText('Invoice deleted.')).toBeNull();
});

test('cancels the deletion when the page is left', async () => {
  const signals: (AbortSignal | null | undefined)[] = [];
  const {unmount} = await openDialog(async (init) => {
    signals.push(init.signal);
    return noAnswer(init);
  });
  fireEvent.click(button('Delete'));

  unmount();

  expect(signals.map((signal) => signal?.aborted)).toStrictEqual([true]);
});
