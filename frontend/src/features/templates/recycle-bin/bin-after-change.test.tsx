// @vitest-environment jsdom
/* Checks that the recycle bin asks for its list after every change. */
import {fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  firstAnswerOnly,
  idOf,
  noContent,
  refusal,
  restoredAnswer,
  summary,
} from '@/lib/api-answers.test-helper';
import {renderPage, resetPage} from '../gallery.test-helper';
import {GallerySession} from '../gallery-session';
import {BinPage} from './bin-page';

afterEach(resetPage);

const invoice = {
  id: idOf('Invoice'),
  name: 'Invoice',
  may_delete: true,
  uploaded_by: null,
  deleted_at: '2026-12-02T12:00:00Z',
  days_left: 7,
  size: 7,
  sha256: 'ab'.repeat(32),
};

function press(name: string) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button);
}

function diskIsFull() {
  return refusal(503, 'The disk is full.');
}

async function openBin(change: () => Response) {
  // No list arrives after the first, so a row that goes is the page's own doing.
  const list = firstAnswerOnly(() => Response.json({templates: [invoice]}));
  const page = renderPage(
    async (request) => (request === 'GET /api/recycle-bin' ? list() : change()),
    <GallerySession inBin>
      <BinPage />
    </GallerySession>,
  );
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  return page;
}

async function listsAsked(requests: ReturnType<typeof renderPage>['requests']) {
  return (await requests()).filter(({method}) => method === 'GET');
}

test.each([
  {
    change: 'a restore',
    answer: () => restoredAnswer(summary('Invoice')),
    message: '"Invoice" is back.',
    rows: 0,
  },
  {
    change: 'a refused restore',
    answer: diskIsFull,
    message: 'Couldn\'t restore "Invoice".',
    rows: 1,
  },
])('asks for the list after $change', async ({answer, message, rows}) => {
  const {requests} = await openBin(answer);

  press('Restore Invoice');

  await screen.findByText(message);
  expect(await listsAsked(requests)).toHaveLength(2);
  const row = {level: 2, name: 'Invoice', hidden: true};
  expect(screen.queryAllByRole('heading', row)).toHaveLength(rows);
});

test.each([
  {
    change: 'a deletion for good',
    answer: noContent,
    message: '"Invoice" was deleted for good.',
    rows: 0,
  },
  {
    change: 'a refused deletion for good',
    answer: diskIsFull,
    message: 'The disk is full.',
    rows: 1,
  },
])('asks for the list after $change', async ({answer, message, rows}) => {
  const {requests} = await openBin(answer);
  press('Delete for good: Invoice');
  await screen.findByRole('alertdialog');

  // In jsdom, the dialog drops out of role queries a moment after it opens.
  fireEvent.click(screen.getByRole('button', {name: 'Delete for good'}));

  await screen.findByText(message, {exact: false});
  expect(await listsAsked(requests)).toHaveLength(2);
  const row = {level: 2, name: 'Invoice', hidden: true};
  expect(screen.queryAllByRole('heading', row)).toHaveLength(rows);
});
