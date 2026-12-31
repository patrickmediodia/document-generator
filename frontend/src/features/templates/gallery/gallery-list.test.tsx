// @vitest-environment jsdom

import {act, fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  later,
  listOf,
  noAnswer,
  refusal,
  summary,
} from '@/lib/api-answers.test-helper';
import {
  chooseTable,
  hasFocus,
  renderGallery,
  resetPage,
} from '../gallery.test-helper';

afterEach(resetPage);

function cardNames() {
  return screen
    .getAllByRole('heading', {level: 2})
    .map((heading) => heading.textContent);
}

function uploadButton() {
  return screen.getByRole<HTMLButtonElement>('button', {name: 'Upload'});
}

function search(text: string) {
  fireEvent.change(screen.getByRole('searchbox', {name: 'Search templates'}), {
    target: {value: text},
  });
}

test('shows a card for each template in the order of the API', async () => {
  renderGallery(() => listOf(summary('Zebra', 1), summary('Apple', 3)));

  await screen.findByRole('heading', {level: 2, name: 'Zebra'});

  expect(screen.getByRole('heading', {level: 1}).textContent).toBe('Templates');
  expect(cardNames()).toStrictEqual(['Zebra', 'Apple']);
  expect(screen.getByRole('status').textContent).toBe('2 templates');
  expect(screen.getByText('1 field')).toBeDefined();
  expect(screen.getByText('3 fields')).toBeDefined();
  const date = new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'}).format(
    new Date('2026-12-20T12:00:00Z'),
  );
  expect(screen.getAllByText(date)).toHaveLength(2);
  expect(screen.getByRole('button', {name: 'Delete Apple'})).toBeDefined();
});

test('uses the current time zone when filtering the cards', async () => {
  const invoice = {...summary('Invoice'), uploaded_at: '2026-01-01T01:00:00Z'};
  function localDate(timeZone: string) {
    return new Date(invoice.uploaded_at).toLocaleDateString(undefined, {
      dateStyle: 'medium',
      timeZone,
    });
  }
  try {
    vi.stubEnv('TZ', 'UTC');
    renderGallery(() => listOf(invoice, summary('Offer')));
    expect(await screen.findByText(localDate('UTC'))).toBeDefined();

    vi.stubEnv('TZ', 'America/New_York');
    search('Invoice');
    const date = screen.getByRole<HTMLTimeElement>('time');
    expect(date.dateTime).toBe(invoice.uploaded_at);
    expect(date.textContent).toBe(localDate('America/New_York'));
  } finally {
    vi.unstubAllEnvs();
  }
});

function chooseGallery() {
  fireEvent.click(screen.getByRole('button', {name: 'View, Table'}));
  fireEvent.click(screen.getByRole('menuitemradio', {name: 'Gallery'}));
}

function indicator() {
  return screen.queryByRole('progressbar', {hidden: true});
}

async function expectRowsAfterWait(elapsed: number) {
  await act(() => vi.advanceTimersByTimeAsync(199 - elapsed));
  expect(indicator()).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(indicator()).not.toBeNull();
}

async function expectSpinnerAfterWait(elapsed = 0) {
  expect(screen.getByText('Loading templates…')).toBeDefined();
  await act(() => vi.advanceTimersByTimeAsync(999 - elapsed));
  expect(indicator()).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(
    screen.getByRole('progressbar', {name: 'Loading templates…'}),
  ).toBeDefined();
}

test('keeps both delays and one announcement across view switches', async () => {
  const switchAt = 100;
  vi.useFakeTimers();
  const {announce} = renderGallery(noAnswer);
  await act(() => vi.advanceTimersByTimeAsync(switchAt));
  chooseTable();
  expect(screen.getByText('Loading templates…')).toBeDefined();
  expect(uploadButton().disabled).toBe(true);
  await expectRowsAfterWait(switchAt);
  expect(screen.queryByRole('progressbar')).toBeNull();
  chooseGallery();
  await expectSpinnerAfterWait(200);
  chooseTable();
  expect(indicator()).not.toBeNull();
  expect(screen.queryByRole('progressbar')).toBeNull();
  chooseGallery();
  expect(
    screen.getByRole('progressbar', {name: 'Loading templates…'}),
  ).toBeDefined();
  expect(announce.mock.calls.map(([message]) => message)).toStrictEqual([
    'Loading templates…',
  ]);
});

test('starts a fresh wait on retry and clears the spinner for an empty list', async () => {
  vi.useFakeTimers();
  const first = later();
  const retry = later();
  let pending = first;
  const {announce} = renderGallery(() => pending.answer);
  await expectSpinnerAfterWait();
  first.send(refusal(503, 'Try later.'));
  await act(() => vi.advanceTimersByTimeAsync(10));
  expect(indicator()).toBeNull();
  expect(screen.queryByText('Loading templates…')).toBeNull();
  pending = retry;
  fireEvent.click(screen.getByRole('button', {name: 'Try again'}));
  await expectSpinnerAfterWait();
  expect(announce.mock.calls.map(([message]) => message)).toStrictEqual([
    'Loading templates…',
    'Loading templates…',
  ]);
  retry.send(listOf());
  await act(() => vi.advanceTimersByTimeAsync(10));
  expect(screen.getByText('Add your first template')).toBeDefined();
  expect(indicator()).toBeNull();
});

test('skips indicators for fast results and a slow background refresh', async () => {
  vi.useFakeTimers();
  const first = later();
  let pending = first;
  const {comeBack, requests} = renderGallery(() => pending.answer);
  await act(() => vi.advanceTimersByTimeAsync(150));
  expect(indicator()).toBeNull();
  first.send(listOf(summary('Invoice')));
  await act(() => vi.advanceTimersByTimeAsync(10));
  expect(cardNames()).toStrictEqual(['Invoice']);
  expect(screen.queryByText('Loading templates…')).toBeNull();
  expect(indicator()).toBeNull();
  pending = later();
  comeBack();
  await act(() => vi.advanceTimersByTimeAsync(1500));
  expect(await requests()).toHaveLength(2);
  expect(cardNames()).toStrictEqual(['Invoice']);
  expect(screen.queryByText('Loading templates…')).toBeNull();
  expect(indicator()).toBeNull();
});

test('invites the first upload when the library is empty', async () => {
  renderGallery(() => listOf());
  chooseTable();

  const title = await screen.findByRole('heading', {
    name: 'Add your first template',
  });

  expect(title).toBeDefined();
  expect(screen.queryByRole('searchbox')).toBeNull();
  expect(uploadButton().disabled).toBe(false);
});

test.each([
  {typed: '  INVOICE ', shown: 'Invoice'},
  {typed: 'Re\u0301sume\u0301', shown: 'R\u00e9sum\u00e9'},
  {typed: 'me\u0301mo', shown: 'me\u0301mo'},
  {typed: 'm\u00e9mo', shown: 'me\u0301mo'},
])('finds "$shown" when "$typed" is typed', async ({typed, shown}) => {
  renderGallery(() =>
    listOf(
      summary('Invoice'),
      summary('R\u00e9sum\u00e9'),
      summary('me\u0301mo'),
    ),
  );
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});

  search(typed);

  expect(cardNames()).toStrictEqual([shown]);
  expect(screen.getByRole('status').textContent).toBe('1 of 3 templates');
});

test('offers to clear a search that matches nothing', async () => {
  renderGallery(() => listOf(summary('Invoice')));
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});

  chooseTable();
  search(' zz ');
  expect(
    screen.getByRole('heading', {name: 'No templates match "zz"'}),
  ).toBeDefined();
  expect(screen.getByRole('status').textContent).toBe('0 of 1 template');
  fireEvent.click(screen.getByText('Clear search'));

  expect(screen.getByRole('table')).toBeDefined();
  expect(cardNames()).toStrictEqual(['Invoice']);
  expect(hasFocus(screen.getByRole('searchbox'))).toBe(true);
});

test.each([
  {
    failure: 'a refusal',
    answer: () => refusal(503, 'Free some disk space.'),
    reason: 'Free some disk space.',
  },
  {
    failure: 'an unreadable answer',
    answer: () => new Response('?'),
    reason: 'Check that the app is running, then try again.',
  },
])('explains $failure and loads again', async ({answer, reason}) => {
  let failing = true;
  renderGallery(() => (failing ? answer() : listOf(summary('Invoice'))));
  await screen.findByRole('heading', {name: "Couldn't load your templates"});
  expect(screen.getByRole('alert').textContent).toContain(reason);

  chooseTable();
  failing = false;
  fireEvent.click(screen.getByRole('button', {name: 'Try again'}));

  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  expect(screen.getByRole('table')).toBeDefined();
  expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true);
});

test('fails after ten seconds without an answer', async () => {
  vi.useFakeTimers();
  renderGallery(noAnswer);

  await act(() => vi.advanceTimersByTimeAsync(10_000));

  expect(
    screen.getByRole('heading', {name: "Couldn't load your templates"}),
  ).toBeDefined();
});

test('cancels the request when the page is left', async () => {
  const {requests, unmount} = renderGallery(noAnswer);
  const sent = await requests();

  unmount();

  expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([true]);
});

function expectOfferRows() {
  expect(screen.queryByRole('list')).toBeNull();
  expect(screen.getByRole('table', {name: 'Templates'})).toBeDefined();
  expect(
    screen.getAllByRole('columnheader').map((cell) => cell.textContent),
  ).toStrictEqual(['Name', 'Fields', 'Uploaded', 'Fingerprint', 'Actions']);
  expect(cardNames()).toStrictEqual(['Offer B', 'Offer A']);
  expect(screen.getByRole('status').textContent).toBe('2 of 3 templates');
  expect(screen.getByText('1')).toBeDefined();
  expect(screen.getByText('3')).toBeDefined();
  expect(screen.getAllByRole('time')).toHaveLength(2);
}

test('switches between cards and rows without changing the search or list', async () => {
  const {requests} = renderGallery(() =>
    listOf(summary('Offer B', 1), summary('Invoice'), summary('Offer A', 3)),
  );
  await screen.findByRole('list');
  search('Offer');
  expect(cardNames()).toStrictEqual(['Offer B', 'Offer A']);
  chooseTable();
  expectOfferRows();

  fireEvent.click(screen.getByRole('button', {name: 'View, Table'}));
  expect(screen.getByRole('menu', {name: 'Template view'})).toBeDefined();
  expect(
    screen.getByRole('menuitemradio', {name: 'Table', checked: true}),
  ).toBeDefined();
  fireEvent.click(
    screen.getByRole('menuitemradio', {name: 'Gallery', checked: false}),
  );
  expect(screen.queryByRole('table')).toBeNull();
  expect(cardNames()).toStrictEqual(['Offer B', 'Offer A']);
  expect(screen.getByRole('status').textContent).toBe('2 of 3 templates');
  expect(await requests()).toHaveLength(1);
});
