// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  idOf,
  noAnswer,
  noContent,
  refusal,
  restoredAnswer,
  summary,
} from '@/lib/api-answers.test-helper';
import {hasFocus, renderPage, resetPage} from '../gallery.test-helper';
import {GallerySession} from '../gallery-session';
import {BinPage} from './bin-page';

afterEach(resetPage);

function deleted(name: string, daysLeft = 7, size = 700_000) {
  return {
    id: idOf(name),
    name,
    may_delete: true,
    uploaded_by: null,
    deleted_at: '2026-12-02T12:00:00Z',
    days_left: daysLeft,
    size,
    sha256: 'ab'.repeat(32),
  };
}

function binOf(...templates: ReturnType<typeof deleted>[]) {
  return Response.json({templates});
}

type Answer = () => Response | Promise<Response>;

interface Bin {
  list?: () => Response | Promise<Response>;
  restore?: Answer;
  purge?: Answer;
}

function rememberingBin() {
  let rows = [deleted('Invoice'), deleted('Offer', 1)];
  return {
    list: () => binOf(...rows),
    note(request: string, answer: Response) {
      if (answer.ok || answer.status === 404) {
        rows = rows.filter(({id}) => !request.includes(id));
      }
    },
  };
}

async function openBin({
  list,
  restore = () => restoredAnswer(summary('Invoice')),
  purge = noContent,
}: Bin = {}) {
  const bin = rememberingBin();
  const page = renderPage(
    async (request) => {
      if (request === 'GET /api/recycle-bin') {
        return (list ?? bin.list)();
      }
      const change = request.startsWith('DELETE') ? purge : restore;
      const answer = await change();
      bin.note(request, answer);
      return answer;
    },
    <GallerySession inBin>
      <BinPage />
    </GallerySession>,
  );
  await waitFor(() =>
    expect(screen.queryByText('Loading the recycle bin…')).toBeNull(),
  );
  return page;
}

async function sent(requests: ReturnType<typeof renderPage>['requests']) {
  return (await requests()).map(({method, path}) => `${method} ${path}`);
}

/** As in a browser, where a button that is pressed has focus. */
function press(name: string, detail = 1) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button, {detail});
}

function names() {
  return screen
    .queryAllByRole('heading', {level: 2})
    .map((heading) => heading.textContent);
}

async function askToPurge() {
  press('Delete for good: Invoice');
  await screen.findByRole('alertdialog', {
    name: 'Delete "Invoice" for good?',
  });
  // In jsdom, the dialog drops out of role queries a moment after it opens, so
  // its button is found at once.
  return screen.getByRole<HTMLButtonElement>('button', {
    name: 'Delete for good',
  });
}

test('lists what is in the bin and how long it stays', async () => {
  await openBin({
    list: () =>
      binOf(deleted('Invoice'), deleted('Offer', 1), deleted('Notes', 0, 0)),
  });

  expect(screen.getByRole('heading', {level: 1}).textContent).toBe(
    'Recycle bin',
  );

  expect(
    screen.getByText(
      'Deleted templates stay here for 30 days and can be restored. They still take up space. Everyone who uses the app can restore them or delete them for good.',
    ),
  ).toBeDefined();
  expect(screen.getByText('3 templates, 1.3 MB')).toBeDefined();
  expect(names()).toStrictEqual(['Invoice', 'Offer', 'Notes']);
  const rows = screen.getAllByRole('listitem').map((row) => row.textContent);
  const date = new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'}).format(
    new Date('2026-12-02T12:00:00Z'),
  );
  expect(rows[0]).toContain(`Deleted on ${date}`);
  expect(rows[0]).toContain('Removed for good in 7 days');
  expect(rows[1]).toContain('Removed for good in 1 day');
  expect(rows[2]).toContain('Removed for good within a day');
});

test('reports a list failure for an unreadable deletion time', async () => {
  await openBin({
    list: () =>
      binOf({...deleted('Invoice'), deleted_at: '2026-01-01T12:00:00+01'}),
  });

  expect(screen.getByText("Couldn't load the recycle bin")).toBeDefined();
});

test('says that the bin is empty', async () => {
  await openBin({list: () => binOf()});

  expect(
    screen.getByRole('heading', {name: 'The recycle bin is empty.'}),
  ).toBeDefined();
  expect(
    screen.getByText('Deleted templates appear here for 30 days.'),
  ).toBeDefined();
});

test('can ask again when the list does not load', async () => {
  let failing = true;
  await openBin({
    list: () =>
      failing ? refusal(503, 'The store is busy.') : binOf(deleted('Invoice')),
  });
  expect(screen.getByText('The store is busy.')).toBeDefined();

  failing = false;
  press('Try again');

  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
});

test('takes a restored template out of the list', async () => {
  const {requests} = await openBin();

  press('Restore Invoice');

  await screen.findByText('"Invoice" is back.');
  expect(names()).toStrictEqual(['Offer']);
  expect(await sent(requests)).toStrictEqual([
    'GET /api/recycle-bin',
    `POST /api/recycle-bin/${idOf('Invoice')}/restore`,
    'GET /api/recycle-bin',
  ]);
  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Offer'})),
    ).toBe(true),
  );
});

test('keeps a restored template out of a list that arrives late', async () => {
  function both() {
    return binOf(deleted('Invoice'), deleted('Offer'));
  }
  let send: (list: Response) => void = () => undefined;
  const late = new Promise<Response>((resolve) => {
    send = resolve;
  });
  let asked = 0;
  let isRestored = false;
  const {requests} = await openBin({
    list: () => {
      asked += 1;
      if (asked === 2) {
        return late;
      }
      return isRestored ? binOf(deleted('Offer')) : both();
    },
    restore: () => {
      isRestored = true;
      return restoredAnswer(summary('Invoice'));
    },
  });
  // Coming back to the tab asks for the list again.
  act(() => {
    document.dispatchEvent(new Event('visibilitychange', {bubbles: true}));
  });
  expect(await requests()).toHaveLength(2);
  press('Restore Invoice');
  await screen.findByText('"Invoice" is back.');

  send(both());
  // Lets the late answer be read.
  await requests();

  expect(names()).toStrictEqual(['Offer']);
});

/** How often a screen reader was told something with these words. */
function timesSaid(announce: {mock: {calls: string[][]}}, words: string) {
  return announce.mock.calls.filter(([said]) => said?.includes(words) === true)
    .length;
}

test('announces the second of two restores too', async () => {
  const {announce} = await openBin({
    restore: () => restoredAnswer(summary('Invoice')),
  });
  press('Restore Invoice');
  await waitFor(() => expect(timesSaid(announce, 'is back')).toBe(1));

  press('Restore Offer');

  await waitFor(() => expect(timesSaid(announce, 'is back')).toBe(2));
});

test('says that a template was deleted for good before the restore', async () => {
  await openBin({
    restore: () => refusal(404, 'Gone.', 'template_not_found'),
  });

  press('Restore Invoice');

  await screen.findByText('"Invoice" was deleted for good.');
  expect(names()).toStrictEqual(['Offer']);
});

test('keeps the row when the restore fails', async () => {
  await openBin({restore: () => refusal(503, 'The disk is full.')});

  press('Restore Invoice');

  await screen.findByText('Couldn\'t restore "Invoice".');
  expect(screen.getByText('The disk is full.')).toBeDefined();
  expect(names()).toStrictEqual(['Invoice', 'Offer']);
});

test('deletes for good after a question', async () => {
  const {requests} = await openBin();
  const confirm = await askToPurge();
  expect(
    screen.getByText(
      "Nobody can bring it back. The Word file on your computer isn't affected.",
    ),
  ).toBeDefined();
  expect(await requests()).toHaveLength(1);

  fireEvent.click(confirm);

  await screen.findByText('"Invoice" was deleted for good.');
  expect(screen.queryByRole('alertdialog')).toBeNull();
  expect(names()).toStrictEqual(['Offer']);
  expect(await sent(requests)).toStrictEqual([
    'GET /api/recycle-bin',
    `DELETE /api/recycle-bin/${idOf('Invoice')}`,
    'GET /api/recycle-bin',
  ]);
});

test('brings the list up to date if the template has left the bin', async () => {
  let hasLeft = false;
  await openBin({
    list: () =>
      hasLeft
        ? binOf(deleted('Offer'))
        : binOf(deleted('Invoice'), deleted('Offer')),
    purge: () => {
      hasLeft = true;
      return refusal(404, 'Not there.', 'template_not_found');
    },
  });

  fireEvent.click(await askToPurge());

  await screen.findByText('"Invoice" is no longer in the recycle bin.');
  expect(screen.getByRole('group').textContent).toContain(
    'The list is up to date now.',
  );
  await waitFor(() => expect(names()).toStrictEqual(['Offer']));
});

test('keeps the question open with the reason when deleting fails', async () => {
  const {requests} = await openBin({purge: noAnswer});
  const confirm = await askToPurge();
  vi.useFakeTimers();
  fireEvent.click(confirm);
  fireEvent.click(confirm);

  await act(() => vi.advanceTimersByTimeAsync(10_000));

  expect(screen.getByText("The app didn't respond.")).toBeDefined();
  fireEvent.click(screen.getByLabelText('Dismiss'));
  expect(hasFocus(confirm)).toBe(true);
  // One deletion for two clicks, and then the list.
  expect(await sent(requests)).toStrictEqual([
    'GET /api/recycle-bin',
    `DELETE /api/recycle-bin/${idOf('Invoice')}`,
    'GET /api/recycle-bin',
  ]);
  expect(screen.getByText('Delete "Invoice" for good?')).toBeDefined();
});

test('takes no notice of the second click of a double click', async () => {
  const {requests} = await openBin();

  press('Restore Invoice', 2);

  expect(await requests()).toHaveLength(1);
});

function title() {
  return screen.getByRole('heading', {level: 1});
}

test('keeps focus when "Cancel" finds the template restored elsewhere', async () => {
  let isRestored = false;
  await openBin({
    list: () =>
      isRestored
        ? binOf(deleted('Offer'))
        : binOf(deleted('Invoice'), deleted('Offer')),
  });
  await askToPurge();
  isRestored = true;

  fireEvent.click(screen.getByText('Cancel'));

  await waitFor(() => expect(names()).toStrictEqual(['Offer']));
  await waitFor(() => expect(hasFocus(title())).toBe(true));
});

test('keeps focus when the answer to a restore is lost', async () => {
  let isRestored = false;
  await openBin({
    list: () => (isRestored ? binOf() : binOf(deleted('Invoice'))),
    restore: noAnswer,
  });
  vi.useFakeTimers();
  press('Restore Invoice');
  isRestored = true;

  await act(() => vi.advanceTimersByTimeAsync(10_000));
  vi.useRealTimers();

  await screen.findByRole('heading', {name: 'The recycle bin is empty.'});
  await waitFor(() => expect(hasFocus(title())).toBe(true));
});

test('keeps a name from reordering the words of the question', async () => {
  const name = 'Invoice\u202Eexe';
  await openBin({list: () => binOf(deleted(name))});

  press(`Delete for good: ${name}`);

  expect(
    await screen.findByText(`Delete "\u2068${name}\u2069" for good?`),
  ).toBeDefined();
});

test('moves focus on though a frame comes before the page is drawn', async () => {
  await openBin({
    list: () => binOf(deleted('Invoice'), deleted('Offer')),
    purge: noContent,
  });
  const confirm = await askToPurge();
  confirm.focus();
  // A frame can be that early, while the question is still on the page.
  vi.stubGlobal('requestAnimationFrame', (frame: FrameRequestCallback) =>
    queueMicrotask(() => frame(0)),
  );

  fireEvent.click(confirm);

  await screen.findByText('"Invoice" was deleted for good.', {exact: false});
  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Offer'})),
    ).toBe(true),
  );
  vi.unstubAllGlobals();
});

test('keeps focus when a second click lands beside the rows', async () => {
  await openBin();
  const button = await screen.findByRole('button', {name: 'Restore Invoice'});

  fireEvent.mouseDown(button, {detail: 1});

  expect(fireEvent.mouseDown(screen.getByRole('main'), {detail: 2})).toBe(
    false,
  );
});

test('a 403 not_permitted closes the dialog and allows only restore if refresh fails', async () => {
  let reads = 0;
  const {requests} = await openBin({
    list: () => {
      reads += 1;
      return reads === 1 ? binOf(deleted('Invoice')) : Response.error();
    },
    purge: () =>
      refusal(403, 'Only an administrator can delete.', 'not_permitted'),
  });
  fireEvent.click(await askToPurge());
  await screen.findByText('Only an administrator can delete.');
  await waitFor(() => expect(reads).toBe(2));
  expect(screen.queryByRole('alertdialog', {hidden: true})).toBeNull();
  expect(screen.queryByRole('button', {name: /Delete for good/u})).toBeNull();
  expect(screen.getByRole('button', {name: 'Restore Invoice'})).toBeDefined();
  expect(
    (await sent(requests)).filter((request) => request.startsWith('DELETE')),
  ).toHaveLength(1);
});

test('keeps the question open after an unrelated 403', async () => {
  await openBin({
    purge: () => refusal(403, 'Check the source.', 'request_not_allowed'),
  });
  const confirm = await askToPurge();
  fireEvent.click(confirm);
  await screen.findByText('Check the source.');
  expect(confirm.isConnected).toBe(true);
  expect(confirm.disabled).toBe(false);
});

test('keeps the question, its reason and focus when a deletion that happened gets no answer', async () => {
  let isThere = true;
  const {requests} = await openBin({
    list: () => (isThere ? binOf(deleted('Invoice')) : binOf()),
    async purge() {
      isThere = false;
      return noAnswer();
    },
  });
  const confirm = await askToPurge();
  confirm.focus();
  vi.useFakeTimers();

  fireEvent.click(confirm);
  await act(() => vi.advanceTimersByTimeAsync(10_000));
  vi.useRealTimers();

  await screen.findByText("The app didn't respond.");
  await waitFor(async () => expect(await requests()).toHaveLength(3));
  expect(confirm.isConnected).toBe(true);
  expect(hasFocus(confirm)).toBe(true);
});

test('closes an open question if a new list revokes permission', async () => {
  let allowed = true;
  const {client} = await openBin({
    list: () => binOf({...deleted('Invoice'), may_delete: allowed}),
  });
  const confirm = await askToPurge();
  allowed = false;
  await act(async () => client.invalidateQueries());
  await waitFor(() => expect(confirm.isConnected).toBe(false));
  expect(screen.getByRole('button', {name: 'Restore Invoice'})).toBeDefined();
});
