// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  hashOf,
  idOf,
  later,
  listOf,
  refusal,
  summary,
  templateAnswer,
  firstAnswerOnly,
} from '@/lib/api-answers.test-helper';
import {
  chooseFiles,
  hasFocus,
  markedCards,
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
  upload?: () => Response | Promise<Response>;
  get?: () => Response | Promise<Response>;
  listed?: (typeof invoice)[];
  holdsLaterLists?: boolean;
}

async function openLibrary({
  upload = () => templateAnswer(200, invoice),
  get = () => templateAnswer(200, invoice),
  listed = [newer, invoice, older],
  holdsLaterLists = false,
}: Answers = {}) {
  function all() {
    return listOf(...listed);
  }
  const list = holdsLaterLists ? firstAnswerOnly(all) : all;
  const gallery = renderGallery((request) => {
    if (request.startsWith('POST')) {
      return upload();
    }
    return request === 'GET /api/templates' ? list() : get();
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
  // The card is the page's own, so no later list may bring it.
  await openLibrary({listed: [newer, older], holdsLaterLists: true});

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
  const {requests} = await openLibrary();
  await uploadCopy();
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});

  fireEvent.click(button('Show template'));

  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Invoice'})),
    ).toBe(true),
  );
  expect((await requests()).at(-1)?.path).toBe(
    `/api/templates/${idOf('Invoice')}`,
  );
  expect(markedCards()).toStrictEqual(['Invoice']);
});

test('says so if the template was deleted for good', async () => {
  let uploads = 0;
  const {requests} = await openLibrary({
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

  await screen.findByText('"Invoice" was deleted for good.');
  expect(screen.getByText('You can upload your file again.')).toBeDefined();
  expect(cardNames()).toStrictEqual(['New', 'Old']);
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));

  fireEvent.click(button('Upload again'));

  await screen.findByText('Invoice uploaded.');
  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
  expect(
    (await requests()).filter(({method}) => method === 'POST'),
  ).toHaveLength(2);
});

test('keeps focus on the page when the next frame comes before the redraw', async () => {
  await openLibrary({
    get: () => refusal(404, 'Gone.', 'template_not_found'),
  });
  await uploadCopy();
  // As on a busy computer: a frame does not wait for React.
  vi.stubGlobal('requestAnimationFrame', (callback: () => void) => {
    callback();
  });

  fireEvent.click(button('Show template'));

  await screen.findByText('"Invoice" was deleted for good.');
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));
});

test('leaves a newer message alone when a late answer says deleted', async () => {
  const template = later();
  await openLibrary({get: async () => template.answer});
  await uploadCopy();
  fireEvent.click(button('Show template'));
  fireEvent.click(button('Dismiss'));
  button('Delete Invoice').focus();

  template.send(refusal(404, 'Gone.', 'template_not_found'));

  await waitFor(() => expect(cardNames()).toStrictEqual(['New', 'Old']));
  // The card took the focused button with it.
  await waitFor(() =>
    expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true),
  );
  expect(screen.queryByText(/was deleted for good/u)).toBeNull();
});

test('keeps focus if the answer lands before an earlier redraw ends', async () => {
  const upload = later();
  const template = later();
  let uploads = 0;
  await openLibrary({
    upload: async () => {
      uploads += 1;
      return uploads === 1 ? templateAnswer(200, invoice) : upload.answer;
    },
    get: async () => template.answer,
  });
  await uploadCopy();
  fireEvent.click(button('Show template'));
  chooseFiles(wordFile('Receipt.docx'));
  button('Delete Invoice').focus();
  // The answer arrives as the upload is drawn, before React runs the effects.
  new MutationObserver((_records, observer) => {
    if (screen.queryByText('Receipt uploaded.')) {
      observer.disconnect();
      template.send(refusal(404, 'Gone.', 'template_not_found'));
    }
  }).observe(document.body, {childList: true, subtree: true});
  // React then schedules its work as it does in a browser.
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', false);

  upload.send(templateAnswer(201, summary('Receipt')));

  await waitFor(() => expect(cardNames()).not.toContain('Invoice'));
  await waitFor(() => expect(hasFocus(screen.getByRole('group'))).toBe(true));
});

test('keeps the card when the API cannot say whether it is there', async () => {
  const {requests} = await openLibrary({
    get: () => refusal(503, 'Busy.', 'storage_unavailable'),
  });
  await uploadCopy();

  fireEvent.click(button('Show template'));

  expect(
    (await requests()).map(({method, path}) => `${method} ${path}`),
  ).toStrictEqual([
    'GET /api/templates',
    'POST /api/templates?filename=Invoice+copy.docx',
    'GET /api/templates',
    `GET /api/templates/${idOf('Invoice')}`,
  ]);
  expect(cardNames()).toStrictEqual(['New', 'Invoice', 'Old']);
  expect(screen.getByText('This template is already here.')).toBeDefined();
});

function noUsableAnswer() {
  return new Response(null, {status: 500});
}

function busy() {
  return refusal(503, 'Busy.', 'server_busy');
}

function found() {
  return templateAnswer(200, invoice);
}

/** Answers each upload with the next of these. */
async function openAnswering(...answers: (() => Response)[]) {
  const [first = found, ...rest] = answers;
  let next = first;
  await openLibrary({
    upload: () => {
      const response = next();
      next = rest.shift() ?? found;
      return response;
    },
  });
}

/** Selects "Try again" on so many messages, one after the other. */
async function tryAgain(times: number): Promise<void> {
  if (times > 0) {
    const retry = await screen.findByRole('button', {name: 'Try again'});
    fireEvent.click(retry);
    await waitFor(() =>
      expect(screen.queryByRole('button', {name: 'Try again'})).not.toBe(retry),
    );
    await tryAgain(times - 1);
  }
}

test.each([
  {chain: 'no answer', answers: [noUsableAnswer]},
  {chain: 'no answer and a refusal', answers: [noUsableAnswer, busy]},
  {
    chain: 'no answer, a refusal and no answer',
    answers: [noUsableAnswer, busy, noUsableAnswer],
  },
])('after $chain, says the file is in the library', async ({answers}) => {
  await openAnswering(...answers);
  chooseFiles(wordFile('Invoice copy.docx'));

  await tryAgain(answers.length);

  await screen.findByText('Your file is in the library.');
  expect(screen.getByRole('group').textContent).toContain(
    'Your file is in the library. It is called "Invoice". 3 fields found.',
  );
  expect(markedCards()).toStrictEqual(['Invoice']);
});

test('after a refusal alone, says the template is here', async () => {
  await openAnswering(busy);
  chooseFiles(wordFile('Invoice copy.docx'));

  await tryAgain(1);

  await screen.findByText('This template is already here.');
  expect(screen.getByRole('group').textContent).toContain(alreadyHere);
});

test.each([
  {then: 'is found at once', answers: [noUsableAnswer], retries: 0},
  {then: 'is refused first', answers: [noUsableAnswer, busy], retries: 1},
])(
  'forgets the missing answer when the next chosen file $then',
  async ({answers, retries}) => {
    await openAnswering(...answers);
    chooseFiles(wordFile('Other.docx'));
    const first = await screen.findByRole('button', {name: 'Try again'});

    chooseFiles(wordFile('Invoice copy.docx'));
    await waitFor(() =>
      expect(screen.queryByRole('button', {name: 'Try again'})).not.toBe(first),
    );
    await tryAgain(retries);

    await screen.findByText('This template is already here.');
    expect(screen.queryByText('Your file is in the library.')).toBeNull();
  },
);
