// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  hashOf,
  listOf,
  refusal,
  summary,
  templateAnswer,
} from '../api-answers.test-helper';
import {
  chooseFiles,
  hasFocus,
  renderGallery,
  resetPage,
  wordFile,
} from '../gallery.test-helper';

afterEach(resetPage);

const older = {...summary('Old'), uploaded_at: '2026-12-01T12:00:00Z'};
const newer = {...summary('New'), uploaded_at: '2026-12-24T12:00:00Z'};
const invoice = summary('Invoice', 3);
const short = hashOf('Invoice').slice(0, 8);
const alreadyHere = `It is called "Invoice" and was uploaded on ${new Intl.DateTimeFormat(
  undefined,
  {dateStyle: 'medium'},
).format(
  new Date(invoice.uploaded_at),
)}. Your file "Invoice copy.docx" has the same fingerprint, ${short}, so nothing was added.`;

interface Answers {
  upload?: () => Response;
  get?: () => Response | Promise<Response>;
  listed?: (typeof invoice)[];
}

async function openLibrary({
  upload = () => templateAnswer(200, invoice),
  get = () => templateAnswer(200, invoice),
  listed = [newer, invoice, older],
}: Answers = {}) {
  const gallery = renderGallery((request) => {
    if (request.startsWith('POST')) {
      return upload();
    }
    return request === 'GET /api/templates' ? listOf(...listed) : get();
  });
  await screen.findByRole('heading', {level: 2, name: 'Old'});
  return gallery;
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

function cardNames() {
  return screen
    .getAllByRole('heading', {level: 2})
    .map((heading) => heading.textContent);
}

function markedCards() {
  return screen
    .getAllByRole('heading', {level: 2})
    .filter((heading) => heading.closest('[data-marked]') !== null)
    .map((heading) => heading.textContent);
}

async function uploadCopy() {
  chooseFiles(wordFile('Invoice copy.docx'));
  await screen.findByText('This template is already here.');
}

test('says that the template is here, and marks its card', async () => {
  await openLibrary();
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});

  await uploadCopy();

  expect(screen.getByRole('group').textContent).toContain(alreadyHere);
  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
  expect(markedCards()).toStrictEqual(['Invoice']);
  expect(screen.getByRole<HTMLInputElement>('searchbox').value).toBe('');

  fireEvent.click(button('Dismiss'));
  expect(markedCards()).toStrictEqual([]);
});

test('adds the card of a template that it had not loaded, by date', async () => {
  await openLibrary({listed: [newer, older]});

  await uploadCopy();

  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
});

test('lists the items left out, as after an upload', async () => {
  await openLibrary({
    upload: () => templateAnswer(200, invoice, ['A', 'B', 'C', 'D']),
  });

  await uploadCopy();

  const bar = within(screen.getByRole('group'));
  expect(bar.getAllByRole('listitem')).toHaveLength(3);
  fireEvent.click(button('Show all 4 items'));
  expect(bar.getAllByRole('listitem')).toHaveLength(4);
});

test('moves to the card, after clearing a search that hides it', async () => {
  const {fetch} = await openLibrary();
  await uploadCopy();
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});

  fireEvent.click(button('Show template'));

  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Invoice'})),
    ).toBe(true),
  );
  expect(fetch.mock.calls.at(-1)?.[0]).toBe('/api/templates/id%20of%20Invoice');
  expect(markedCards()).toStrictEqual(['Invoice']);
});

test('says so if the template has just been deleted', async () => {
  let uploads = 0;
  const {fetch} = await openLibrary({
    upload: () => {
      uploads += 1;
      return templateAnswer(uploads === 1 ? 200 : 201, invoice);
    },
    get: () => refusal(404, 'Gone.', 'template_not_found'),
  });
  await uploadCopy();

  // The upload has moved focus a frame after its message.
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('searchbox'))).toBe(true),
  );
  // A click in a browser focuses the button. A click made here does not.
  button('Show template').focus();
  fireEvent.click(button('Show template'));

  await screen.findByText('"Invoice" has just been deleted.');
  expect(screen.getByText('You can upload your file again.')).toBeDefined();
  expect(cardNames()).toStrictEqual(['New', 'Old']);
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));

  fireEvent.click(button('Upload again'));

  await screen.findByText('Invoice uploaded.');
  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
  expect(
    fetch.mock.calls.filter(([, init]) => init.method === 'POST'),
  ).toHaveLength(2);
});

test('leaves a newer message alone when a late answer says deleted', async () => {
  let answer: ((response: Response) => void) | undefined;
  await openLibrary({
    get: async () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  await uploadCopy();
  fireEvent.click(button('Show template'));
  fireEvent.click(button('Dismiss'));

  answer?.(refusal(404, 'Gone.', 'template_not_found'));

  await waitFor(() => expect(cardNames()).toStrictEqual(['New', 'Old']));
  expect(screen.queryByText(/has just been deleted/u)).toBeNull();
});

test('keeps the card when the API cannot say whether it is there', async () => {
  const {fetch} = await openLibrary({
    get: () => refusal(503, 'Busy.', 'storage_unavailable'),
  });
  await uploadCopy();

  fireEvent.click(button('Show template'));

  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(3));
  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
  expect(screen.getByText('This template is already here.')).toBeDefined();
});

test.each([
  {
    first: 'no answer',
    fail: () => new Response(null, {status: 500}),
    title: 'Your file is in the library.',
    text: 'Your file is in the library. It is called "Invoice". 3 fields found.',
  },
  {
    first: 'a refusal',
    fail: () => refusal(503, 'Busy.', 'server_busy'),
    title: 'This template is already here.',
    text: `This template is already here. ${alreadyHere}`,
  },
])('after $first, says "$title"', async ({fail, title, text}) => {
  let failing = true;
  await openLibrary({
    upload: () => (failing ? fail() : templateAnswer(200, invoice)),
  });
  chooseFiles(wordFile('Invoice copy.docx'));
  await screen.findByRole('button', {name: 'Try again'});

  failing = false;
  fireEvent.click(button('Try again'));

  await screen.findByText(title);
  expect(screen.getByRole('group').textContent).toContain(text);
  expect(markedCards()).toStrictEqual(['Invoice']);
});
