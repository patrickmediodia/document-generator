// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  idOf,
  listOf,
  noAnswer,
  noContent,
  refusal,
  restoredAnswer,
  summary,
  summaryIn,
} from '@/lib/api-answers.test-helper';
import {
  galleryMessage,
  hasFocus,
  markedCards,
  renderGallery,
  resetPage,
} from '../gallery.test-helper';

afterEach(resetPage);

const invoice = summary('Invoice');

type Answer = () => Response | Promise<Response>;

interface Library {
  deletion?: Answer;
  restore?: Answer;
  list?: () => Response;
}

function rememberingLibrary(deletion: Answer, restore: Answer) {
  let listed = [invoice];
  return {
    list: () => listOf(...listed),
    async delete() {
      const answer = await deletion();
      if (answer.status === 204 || answer.status === 404) {
        listed = [];
      }
      return answer;
    },
    async restore() {
      const answer = await restore();
      if (answer.ok) {
        listed = [await summaryIn(answer)];
      }
      return answer;
    },
  };
}

/** A gallery with "Invoice" in it, ready to be deleted. */
async function openGallery({
  deletion = noContent,
  restore = () => restoredAnswer(invoice),
  list,
}: Library = {}) {
  const library = rememberingLibrary(deletion, restore);
  const gallery = renderGallery((request) => {
    if (request.startsWith('DELETE')) {
      return library.delete();
    }
    return request.startsWith('POST')
      ? library.restore()
      : (list ?? library.list)();
  });
  await screen.findByRole('button', {name: 'Delete Invoice'});
  return gallery;
}

async function sent(requests: ReturnType<typeof renderGallery>['requests']) {
  return (await requests()).map(({method, path}) => `${method} ${path}`);
}

/** As in a browser, where a button that is pressed has focus. */
function press(name: string, detail = 1) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button, {detail});
}

function card() {
  return screen.queryByRole('heading', {level: 2, name: 'Invoice'});
}

function message() {
  return galleryMessage();
}

async function deleteInvoice() {
  press('Delete Invoice');
  await screen.findByText('"Invoice" is in the recycle bin.');
}

test('moves the template to the recycle bin without asking', async () => {
  const {requests, announce} = await openGallery();

  await deleteInvoice();

  expect(screen.queryByRole('alertdialog')).toBeNull();
  expect(message().textContent).toContain('You can restore it for 30 days.');
  expect(card()).toBeNull();
  expect(await sent(requests)).toStrictEqual([
    'GET /api/templates',
    `DELETE /api/templates/${idOf('Invoice')}`,
    'GET /api/templates',
  ]);
  await waitFor(() => expect(hasFocus(message())).toBe(true));
  await waitFor(() =>
    expect(announce.mock.calls.at(-1)?.[0]).toContain(
      '"Invoice" is in the recycle bin.',
    ),
  );
});

test('brings the card back with "Undo"', async () => {
  const {requests} = await openGallery();
  await deleteInvoice();

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(card()).not.toBeNull();
  expect(await sent(requests)).toStrictEqual([
    'GET /api/templates',
    `DELETE /api/templates/${idOf('Invoice')}`,
    'GET /api/templates',
    `POST /api/recycle-bin/${idOf('Invoice')}/restore`,
    'GET /api/templates',
  ]);
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('link', {name: 'Invoice'}))).toBe(true),
  );
});

test('shows the card that "Undo" brings back, though a search hid it', async () => {
  await openGallery({list: () => listOf(invoice, summary('Offer'))});
  await deleteInvoice();
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'off'}});

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(card()).not.toBeNull();
});

test('says under which name it is back if its name is taken', async () => {
  const renamed = {...summary('Invoice (2)'), id: invoice.id};
  await openGallery({restore: () => restoredAnswer(renamed)});
  await deleteInvoice();

  press('Undo');

  await screen.findByText('Your template is back as "Invoice (2)".');
  expect(message().textContent).toContain(
    'Another template is called "Invoice" now.',
  );
});

test('shows the template that has the name after "Undo" for a taken name', async () => {
  const renamed = {...summary('Invoice (2)'), id: invoice.id};
  const other = {...summary('Invoice'), id: summary('Lease').id};
  let isBack = false;
  await openGallery({
    restore: () => {
      isBack = true;
      return restoredAnswer(renamed);
    },
    list: () => (isBack ? listOf(other, renamed) : listOf(invoice)),
  });
  await deleteInvoice();

  press('Undo');

  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  expect(
    screen.getByRole('heading', {level: 2, name: 'Invoice (2)'}),
  ).toBeDefined();
});

test('puts "Undo" before "Dismiss" for the keyboard', async () => {
  await openGallery();
  await deleteInvoice();

  const names = within(message())
    .getAllByRole('button')
    .map((each) => each.getAttribute('aria-label') ?? each.textContent);

  expect(names).toStrictEqual(['Undo', 'Dismiss']);
});

test('says that it was deleted for good when "Undo" comes too late', async () => {
  await openGallery({
    restore: () => refusal(404, 'Gone.', 'template_not_found'),
  });
  await deleteInvoice();

  press('Undo');

  await screen.findByText('"Invoice" was deleted for good.');
  expect(message().textContent).toContain(
    'If you still have the Word file, upload it again.',
  );
  expect(screen.queryByRole('button', {name: 'Undo'})).toBeNull();
});

test('says that it was deleted for good when it was gone before', async () => {
  await openGallery({
    deletion: () => refusal(404, 'Gone.', 'template_not_found'),
  });

  press('Delete Invoice');

  await screen.findByText('"Invoice" was deleted for good.');
  expect(card()).toBeNull();
});

test('keeps the card and offers to try again when the API refuses', async () => {
  let failing = true;
  await openGallery({
    deletion: () =>
      failing ? refusal(503, 'The store is busy.') : noContent(),
  });
  press('Delete Invoice');
  await screen.findByText('Couldn\'t delete "Invoice".');
  expect(screen.getByText('The store is busy.')).toBeDefined();
  expect(card()).not.toBeNull();

  failing = false;
  press('Try again');

  await screen.findByText('"Invoice" is in the recycle bin.');
});

test('announces a failed deletion ahead of other speech', async () => {
  const {announce} = await openGallery({
    deletion: () => refusal(503, 'The store is busy.'),
  });

  press('Delete Invoice');

  await waitFor(() =>
    expect(announce).toHaveBeenCalledWith(
      expect.stringContaining('Couldn\'t delete "Invoice".'),
      {priority: 'high'},
    ),
  );
});

test('does not claim to know what an unanswered deletion did', async () => {
  let isThere = true;
  const {requests} = await openGallery({
    deletion: noAnswer,
    list: () => (isThere ? listOf(invoice) : listOf()),
  });
  vi.useFakeTimers();
  press('Delete Invoice');
  isThere = false;

  await act(() => vi.advanceTimersByTimeAsync(10_000));
  vi.useRealTimers();

  await screen.findByText('Couldn\'t confirm that "Invoice" was deleted.');
  expect(screen.getByText("The app didn't respond.")).toBeDefined();
  // The list is asked for again, so that it shows what happened.
  await waitFor(() => expect(card()).toBeNull());
  expect(await requests()).toHaveLength(3);
  expect(screen.getByRole('button', {name: 'Try again'})).toBeDefined();
  // The card that had focus is gone with that answer.
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true),
  );
});

test('sends one request for a button pressed again', async () => {
  const {requests} = await openGallery({deletion: noAnswer});

  press('Delete Invoice');
  press('Delete Invoice');

  expect(await requests()).toHaveLength(2);
  expect(
    screen
      .getByRole('button', {name: 'Delete Invoice'})
      .getAttribute('aria-disabled'),
  ).toBe('true');
});

test('takes no notice of the second click of a double click', async () => {
  const {requests} = await openGallery();

  press('Delete Invoice', 2);

  expect(await requests()).toHaveLength(1);
});

test('keeps the second click of a double click from following a link', async () => {
  await openGallery();

  // The cards move under the pointer, so it can land on a card's name.
  const isFollowed = fireEvent.click(
    screen.getByRole('link', {name: 'Invoice'}),
    {detail: 2},
  );

  expect(isFollowed).toBe(false);
});

test('outlines the card that "Undo" has brought back', async () => {
  await openGallery();
  await deleteInvoice();

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(markedCards()).toStrictEqual(['Invoice']);
});

test('keeps focus when a second click lands between the cards', async () => {
  await openGallery();
  const button = screen.getByRole('button', {name: 'Delete Invoice'});

  fireEvent.mouseDown(button, {detail: 1});
  const movesFocus = fireEvent.mouseDown(screen.getByRole('main'), {detail: 2});

  expect(movesFocus).toBe(false);
});

test('leaves a double click on text to select a word', async () => {
  await openGallery();
  fireEvent.mouseDown(screen.getByRole('button', {name: 'Delete Invoice'}), {
    detail: 1,
  });
  const text = screen.getByRole('heading', {level: 1});

  fireEvent.mouseDown(text, {detail: 1});

  expect(fireEvent.mouseDown(text, {detail: 2})).toBe(true);
});

test('a 403 not_permitted ends deletion even if the permission refresh fails', async () => {
  let reads = 0;
  const {requests} = await openGallery({
    deletion: () =>
      refusal(403, 'Only the uploader can delete.', 'not_permitted'),
    list: () => {
      reads += 1;
      return reads === 1 ? listOf(invoice) : Response.error();
    },
  });
  press('Delete Invoice');
  await screen.findByText('Only the uploader can delete.');
  await waitFor(() => expect(reads).toBe(2));
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  expect(screen.queryByRole('button', {name: 'Delete Invoice'})).toBeNull();
  expect(card()).not.toBeNull();
  expect(
    (await sent(requests)).filter((request) => request.startsWith('DELETE')),
  ).toHaveLength(1);
});

test('keeps retry for other 403 responses only while permission lasts', async () => {
  let allowed = true;
  const gallery = await openGallery({
    deletion: () => refusal(403, 'Check the source.', 'request_not_allowed'),
    list: () => listOf({...invoice, may_delete: allowed}),
  });
  press('Delete Invoice');
  await screen.findByText('Check the source.');
  expect(screen.getByRole('button', {name: 'Try again'})).toBeDefined();
  allowed = false;
  gallery.comeBack();
  await waitFor(() =>
    expect(screen.queryByRole('button', {name: 'Delete Invoice'})).toBeNull(),
  );
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
});
