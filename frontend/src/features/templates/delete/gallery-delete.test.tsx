// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {listOf, noAnswer, refusal, summary} from '../api-answers.test-helper';
import {hasFocus, renderGallery, resetPage} from '../gallery.test-helper';

afterEach(resetPage);

type Deletion = (init: RequestInit) => Response | Promise<Response>;

function deleted() {
  return new Response(null, {status: 204});
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

async function openDialog(deletion: Deletion) {
  const gallery = renderGallery((request, init) =>
    request.startsWith('DELETE') ? deletion(init) : listOf(summary('Invoice')),
  );
  const opener = await screen.findByRole('button', {name: 'Delete Invoice'});
  fireEvent.click(opener);
  await screen.findByRole('alertdialog', {name: 'Delete "Invoice"?'});
  // In jsdom, the dialog drops out of role queries a moment after it opens, so
  // its buttons are found at once.
  return {...gallery, cancel: button('Cancel'), confirm: button('Delete')};
}

// Where focus goes is left to the browser tests: jsdom has no layout.
test.each([
  {way: 'Cancel', leave: (cancel: Element) => fireEvent.click(cancel)},
  {
    way: 'Escape',
    leave: (cancel: Element) => fireEvent.keyDown(cancel, {key: 'Escape'}),
  },
])('changes nothing on $way', async ({leave}) => {
  const {fetch, cancel} = await openDialog(deleted);

  leave(cancel);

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
  const {fetch, announce, confirm} = await openDialog(respond);

  fireEvent.click(confirm);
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
  const {confirm} = await openDialog(() =>
    failing ? refusal(503, 'The store is busy.') : deleted(),
  );
  fireEvent.click(confirm);
  await screen.findByText('The store is busy.');
  expect(screen.getByText("Couldn't delete the template.")).toBeDefined();
  expect(screen.queryByText('Invoice deleted.')).toBeNull();

  failing = false;
  fireEvent.click(confirm);

  await screen.findByText('Invoice deleted.');
});

test('holds still while deleting and gives up after ten seconds', async () => {
  const {fetch, cancel, confirm} = await openDialog(noAnswer);
  vi.useFakeTimers();

  fireEvent.click(confirm);
  fireEvent.click(confirm);
  fireEvent.click(cancel);
  fireEvent.keyDown(cancel, {key: 'Escape'});
  await act(() => vi.advanceTimersByTimeAsync(9999));

  expect(confirm.textContent).toBe('Deleting…');
  expect(confirm.getAttribute('aria-disabled')).toBe('true');
  expect(cancel.getAttribute('aria-disabled')).toBe('true');
  expect(fetch).toHaveBeenCalledTimes(2);

  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(screen.getByText("The app didn't respond. Try again.")).toBeDefined();
  expect(confirm.textContent).toBe('Delete');
  expect(screen.queryByText('Invoice deleted.')).toBeNull();
});

test('cancels the deletion when the page is left', async () => {
  const signals: (AbortSignal | null | undefined)[] = [];
  const {unmount, confirm} = await openDialog(async (init) => {
    signals.push(init.signal);
    return noAnswer(init);
  });
  fireEvent.click(confirm);

  unmount();

  expect(signals.map((signal) => signal?.aborted)).toStrictEqual([true]);
});

test('keeps a card deleted when an older list arrives afterwards', async () => {
  let lists = 0;
  let sendOldList: (list: Response) => void = () => undefined;
  const {comeBack} = renderGallery((request) => {
    if (request.startsWith('DELETE')) {
      return deleted();
    }
    lists += 1;
    if (lists === 2) {
      return new Promise<Response>((resolve) => {
        sendOldList = resolve;
      });
    }
    return lists === 1 ? listOf(summary('Invoice')) : listOf();
  });
  const opener = await screen.findByRole('button', {name: 'Delete Invoice'});
  comeBack();
  fireEvent.click(opener);
  await screen.findByRole('alertdialog', {name: 'Delete "Invoice"?'});
  fireEvent.click(button('Delete'));
  await screen.findByText('Invoice deleted.');

  await act(async () => {
    sendOldList(listOf(summary('Invoice')));
    await Promise.resolve();
  });

  expect(screen.queryByRole('heading', {name: 'Invoice'})).toBeNull();
  expect(
    screen.getByRole('heading', {name: 'Add your first template'}),
  ).toBeDefined();
});

test('says that the template goes to the recycle bin', async () => {
  await openDialog(deleted);

  expect(
    screen.getByText(
      "It goes to the recycle bin, which removes it after 30 days. The Word file you uploaded it from isn't affected.",
    ),
  ).toBeDefined();
});
