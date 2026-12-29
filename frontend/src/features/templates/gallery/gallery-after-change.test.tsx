// @vitest-environment jsdom
/* Checks that the gallery asks for its list after every change. */
import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  createdTemplate,
  firstAnswerOnly,
  later,
  listOf,
  noContent,
  refusal,
  restoredAnswer,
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

const invoice = summary('Invoice');
const offer = summary('Offer');
const lease = summary('Lease');

type Answer = () => Response | Promise<Response>;

interface Library {
  list?: Answer;
  upload?: Answer;
  deletion?: Answer;
  restore?: Answer;
  get?: Answer;
}

async function openGallery({
  list = () => listOf(invoice, offer),
  upload = () => createdTemplate('Lease', 2),
  deletion = noContent,
  restore = () => restoredAnswer(invoice),
  get = () => templateAnswer(200, invoice),
}: Library = {}) {
  const gallery = renderGallery(async (request) => {
    if (request === 'GET /api/templates') {
      return list();
    }
    if (request.startsWith('GET')) {
      return get();
    }
    if (request.startsWith('DELETE')) {
      return deletion();
    }
    return request.includes('/restore') ? restore() : upload();
  });
  await screen.findByRole('link', {name: 'Offer'});
  return gallery;
}

async function listsAsked(
  requests: ReturnType<typeof renderGallery>['requests'],
) {
  return (await requests()).filter(
    ({method, path}) => method === 'GET' && path === '/api/templates',
  );
}

function press(name: string) {
  const button = screen.getByRole('button', {name});
  button.focus();
  fireEvent.click(button);
}

function diskIsFull() {
  return refusal(503, 'The disk is full.');
}

test.each([
  {
    change: 'a deletion',
    library: {},
    message: '"Invoice" is in the recycle bin.',
  },
  {
    change: 'a refused deletion',
    library: {deletion: diskIsFull},
    message: 'Couldn\'t delete "Invoice".',
  },
])('asks for the list after $change', async ({library, message}) => {
  const {requests} = await openGallery(library);

  press('Delete Invoice');

  await screen.findByText(message);
  expect(await listsAsked(requests)).toHaveLength(2);
});

test.each([
  {change: 'an upload', upload: undefined, message: 'Lease uploaded.'},
  {
    change: 'a refused upload',
    upload: diskIsFull,
    message: 'The disk is full.',
  },
])('asks for the list after $change', async ({upload, message}) => {
  const {requests} = await openGallery(upload && {upload});

  chooseFiles(wordFile('Lease.docx'));

  await screen.findByText(message, {exact: false});
  expect(await listsAsked(requests)).toHaveLength(2);
});

test.each([
  {change: 'a restore', restore: undefined, message: '"Invoice" is back.'},
  {
    change: 'a refused restore',
    restore: diskIsFull,
    message: 'Couldn\'t restore "Invoice".',
  },
])('asks for the list after $change', async ({restore, message}) => {
  const {requests} = await openGallery(restore && {restore});
  press('Delete Invoice');
  await screen.findByText('"Invoice" is in the recycle bin.');
  const before = (await listsAsked(requests)).length;

  press('Undo');

  await screen.findByText(message);
  expect(await listsAsked(requests)).toHaveLength(before + 1);
});

/** Lists "Invoice" and "Offer" first, and then what the test sends. */
function listThenHeld() {
  const held = [later(), later()];
  let asked = 0;
  return {
    held,
    list: async () => {
      asked += 1;
      return asked === 1
        ? listOf(invoice, offer)
        : (held[asked - 2]?.answer ?? listOf());
    },
  };
}

test.each([
  {
    change: 'a deletion',
    run: () => press('Delete Invoice'),
    message: '"Invoice" is in the recycle bin.',
    cards: ['Offer'],
  },
  {
    change: 'an upload',
    run: () => chooseFiles(wordFile('Lease.docx')),
    message: 'Lease uploaded.',
    cards: ['Lease', 'Invoice', 'Offer'],
  },
])(
  'shows $change before the new list arrives',
  async ({run, message, cards}) => {
    await openGallery({
      list: firstAnswerOnly(() => listOf(invoice, offer)),
    });

    run();

    await screen.findByText(message);
    expect(
      screen
        .getAllByRole('heading', {level: 2})
        .map((heading) => heading.textContent),
    ).toStrictEqual(cards);
  },
);

test('shows a restore before the new list arrives', async () => {
  await openGallery({list: firstAnswerOnly(() => listOf(invoice, offer))});
  press('Delete Invoice');
  await screen.findByText('"Invoice" is in the recycle bin.');

  press('Undo');

  await screen.findByText('"Invoice" is back.');
  expect(screen.getByRole('link', {name: 'Invoice'})).toBeDefined();
});

test('shows what others did once a change has been made', async () => {
  let isDeleted = false;
  await openGallery({
    list: () => (isDeleted ? listOf(offer, lease) : listOf(invoice, offer)),
    deletion: () => {
      isDeleted = true;
      return noContent();
    },
  });

  press('Delete Invoice');

  await expect(
    screen.findByRole('link', {name: 'Lease'}),
  ).resolves.toBeDefined();
});

test('keeps focus when the list after a change takes its card', async () => {
  const {held, list} = listThenHeld();
  await openGallery({list});
  press('Delete Invoice');
  await screen.findByText('"Invoice" is in the recycle bin.');
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));
  const card = screen.getByRole('link', {name: 'Offer'});
  act(() => card.focus());

  held[0]?.send(listOf(lease));

  await screen.findByRole('link', {name: 'Lease'});
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true),
  );
});

test('drops the list of the first of two changes that overlap', async () => {
  const {held, list} = listThenHeld();
  const {requests} = await openGallery({list});
  press('Delete Invoice');
  await screen.findByText('"Invoice" is in the recycle bin.');
  expect(await listsAsked(requests)).toHaveLength(2);

  press('Delete Offer');
  await screen.findByText('"Offer" is in the recycle bin.');

  const sent = await listsAsked(requests);
  expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([
    false,
    true,
    false,
  ]);
  // The answer to the given-up request still holds "Offer".
  held[0]?.send(listOf(offer));
  await requests();
  expect(screen.queryByRole('link', {name: 'Offer'})).toBeNull();
  held[1]?.send(listOf(lease));
  await expect(
    screen.findByRole('link', {name: 'Lease'}),
  ).resolves.toBeDefined();
});

test('asks again for a list that runs as a template is found gone', async () => {
  const held = later();
  let isHeld = false;
  const {requests, comeBack} = await openGallery({
    list: async () => (isHeld ? held.answer : listOf(invoice, offer)),
    upload: () => templateAnswer(200, invoice),
    get: () => refusal(404, 'Gone.', 'template_not_found'),
  });
  chooseFiles(wordFile('Invoice copy.docx'));
  await screen.findByText('This template is already here.');
  await requests();
  isHeld = true;
  comeBack();
  const before = (await listsAsked(requests)).length;

  press('Show template');

  await screen.findByText('"Invoice" has just been deleted.');
  const sent = await listsAsked(requests);
  expect(sent).toHaveLength(before + 1);
  expect(sent.at(-2)?.signal.aborted).toBe(true);
});
