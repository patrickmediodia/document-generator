// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  createdTemplate,
  later,
  listOf,
  noAnswer,
  refusal,
  summary,
  summaryIn,
  templateAnswer,
} from '@/lib/api-answers.test-helper';
import {
  galleryMessage,
  chooseFiles,
  hasFocus,
  renderGallery,
  resetPage,
  wordFile,
} from '../gallery.test-helper';

afterEach(resetPage);

type Upload = (sent: Request) => Response | Promise<Response>;

/** A library that holds one template and answers uploads as told. */
async function openLibrary(upload: Upload) {
  let listed = [summary('Invoice')];
  const gallery = renderGallery(async (request, sent) => {
    if (!request.startsWith('POST')) {
      return listOf(...listed);
    }
    const answer = await upload(sent);
    if (answer.status === 201) {
      listed = [await summaryIn(answer), ...listed];
    }
    return answer;
  });
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  return gallery;
}

type Requests = ReturnType<typeof renderGallery>['requests'];

async function uploads(requests: Requests) {
  return (await requests()).filter(({method}) => method === 'POST');
}

/** What each upload sent: the address with the file's name, and the content. */
async function sentFiles(requests: Requests) {
  return Promise.all(
    (await uploads(requests)).map(async ({path, bytes}) => [
      path,
      await bytes(),
    ]),
  );
}

/** A file whose content no other file has, and what sending it looks like. */
function leaseFile() {
  // A ZIP file's start, which no text holds, and then a byte of its own.
  const content = new Uint8Array([0x50, 0x4b, 3, 4, 0xff, 0xfe, 0, 0x80, 7]);
  const file = new File([content], 'Lease.docx');
  const sent = ['/api/templates?filename=Lease.docx', content];
  return {file, sent};
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

function cardNames() {
  return screen
    .getAllByRole('heading', {level: 2})
    .map((heading) => heading.textContent);
}

test('names the file and keeps search working during an upload', async () => {
  const {announce, requests} = await openLibrary(noAnswer);
  button('Upload').focus();

  await act(async () => {
    chooseFiles(wordFile('Lease.docx'));
    chooseFiles(wordFile('Second.docx'));
    // Query tells React about the upload in a microtask.
    await Promise.resolve();
  });

  expect(screen.getByText('Uploading Lease.docx')).toBeDefined();
  const progress = screen.getByRole('progressbar');
  expect(progress.getAttribute('aria-valuenow')).toBeNull();
  expect(announce.mock.calls.at(-1)?.[0]).toBe(
    'Uploading Lease.docx. Checking the document for fields…',
  );
  expect(button('Upload').getAttribute('aria-disabled')).toBe('true');
  expect(hasFocus(button('Upload'))).toBe(true);
  expect(await uploads(requests)).toHaveLength(1);
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});
  expect(screen.getByRole('status').textContent).toBe('0 of 1 template');
});

test('puts the new template first and clears the search', async () => {
  const {announce} = await openLibrary(() => createdTemplate('Lease', 8));
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});

  chooseFiles(wordFile('Lease.docx'));

  await screen.findByRole('heading', {level: 2, name: 'Lease'});
  expect(cardNames()).toStrictEqual(['Lease', 'Invoice']);
  expect(screen.getByRole<HTMLInputElement>('searchbox').value).toBe('');
  expect(screen.getByText('Lease uploaded.')).toBeDefined();
  expect(screen.getByText('8 fields found.')).toBeDefined();
  // The message bar announces itself a moment after it appears.
  await waitFor(() =>
    expect(announce.mock.calls.at(-1)?.[0]).toContain(
      'Lease uploaded. 8 fields',
    ),
  );
  expect(screen.queryByRole('progressbar')).toBeNull();

  fireEvent.click(button('Dismiss'));
  await waitFor(() => expect(screen.queryByText('Lease uploaded.')).toBeNull());
  expect(hasFocus(button('Upload'))).toBe(true);
});

test.each([
  {notices: [], title: 'Lease uploaded.', listed: 0},
  {notices: ['A'], title: 'Lease uploaded, with 1 item to check.', listed: 1},
  {
    notices: ['A', 'B', 'C'],
    title: 'Lease uploaded, with 3 items to check.',
    listed: 3,
  },
  {
    notices: ['A', 'B', 'C', '<b>D</b>'],
    title: 'Lease uploaded, with 4 items to check.',
    listed: 3,
  },
])('lists $listed of the notices', async ({notices, title, listed}) => {
  await openLibrary(() => createdTemplate('Lease', 1, notices));

  chooseFiles(wordFile('Lease.docx'));

  await screen.findByText(title);
  const items = screen
    .queryAllByRole('listitem')
    .map((item) => item.textContent);
  // The cards are list items too.
  expect(items.slice(0, -2)).toStrictEqual(notices.slice(0, listed));
  const showAll = screen.queryByRole('button', {name: /^Show all/u});
  expect(showAll !== null).toBe(notices.length > 3);
});

test.each([
  ['differing_checkboxes', 'Boxes named "agreed" are not all ticked alike.'],
  ['starts_empty', '"Company" starts empty.'],
  ['differing_titles', '"Street" and "City" have the same tag.'],
])('asks to check %s, apart from what was left out', async (code, differ) => {
  await openLibrary(() =>
    createdTemplate('Lease', 2, ['Terms is locked.', {code, message: differ}]),
  );

  chooseFiles(wordFile('Lease.docx'));

  await screen.findByText('Lease uploaded, with 2 items to check.');
  expect(
    screen
      .getAllByRole('list')
      .slice(0, 2)
      .map((list) => [list.previousSibling?.textContent, list.textContent]),
  ).toStrictEqual([
    [' Please check:', differ],
    [' These items were left as they are:', 'Terms is locked.'],
  ]);
});

test('shows every notice on request and keeps focus on the message', async () => {
  await openLibrary(() => createdTemplate('Lease', 2, ['A', 'B', 'C', 'D']));
  chooseFiles(wordFile('Lease.docx'));

  fireEvent.click(
    await screen.findByRole('button', {name: 'Show all 4 items'}),
  );

  expect(screen.getByText('D')).toBeDefined();
  expect(screen.queryByRole('button', {name: /^Show all/u})).toBeNull();
  expect(hasFocus(galleryMessage())).toBe(true);
});

test.each([413, 415, 422])(
  'offers another file after a %i refusal',
  async (status) => {
    await openLibrary(() => refusal(status, 'Not this one.'));
    const picker = vi.spyOn(screen.getByLabelText('Word file'), 'click');

    chooseFiles(wordFile('Lease.docx'));
    await screen.findByText("Couldn't upload Lease.docx.");

    expect(screen.getByText('Not this one.')).toBeDefined();
    fireEvent.click(button('Choose another file'));
    expect(picker).toHaveBeenCalledTimes(1);
  },
);

test.each([
  {status: 403, code: 'request_not_allowed'},
  {status: 422 + 81, code: 'server_busy'},
  {status: 500, code: 'something_new'},
])('resends the same file after $code', async ({status, code}) => {
  let failing = true;
  const {requests} = await openLibrary(() =>
    failing
      ? refusal(status, 'Wait a bit.', code)
      : createdTemplate('Lease', 2),
  );
  const {file, sent} = leaseFile();
  chooseFiles(file);
  await screen.findByText('Wait a bit.');

  failing = false;
  fireEvent.click(button('Try again'));

  await screen.findByText('Lease uploaded.');
  await expect(sentFiles(requests)).resolves.toStrictEqual([sent, sent]);
  expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true);
});

test('shows the reason of a check that failed, unknown to the page', async () => {
  await openLibrary(() => refusal(422, 'The check failed.', 'check_failed'));

  chooseFiles(wordFile('Lease.docx'));

  await screen.findByText('The check failed.');
  expect(button('Choose another file')).toBeDefined();
});

test('offers to try again when an upload gets no usable answer', async () => {
  let failing = true;
  const {requests} = await openLibrary(() =>
    failing ? new Response(null, {status: 500}) : createdTemplate('Lease', 2),
  );
  const {file, sent} = leaseFile();
  chooseFiles(file);
  await screen.findByText("Couldn't confirm the upload of Lease.docx.");
  expect(
    screen.getByText(
      'The template may have been saved. You can try again: the same file is never stored twice.',
    ),
  ).toBeDefined();
  await waitFor(() => expect(screen.queryByText('Lease uploaded.')).toBeNull());

  failing = false;
  fireEvent.click(button('Try again'));

  await screen.findByText('Lease uploaded.');
  expect(screen.queryByText(/Couldn't confirm/u)).toBeNull();
  await expect(sentFiles(requests)).resolves.toStrictEqual([sent, sent]);
  expect(hasFocus(screen.getByRole('heading', {level: 1}))).toBe(true);
});

test('clears the search after trying again, so that the template shows', async () => {
  let failing = true;
  await openLibrary(() =>
    failing
      ? new Response(null, {status: 500})
      : templateAnswer(200, summary('Invoice')),
  );
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});
  chooseFiles(wordFile('Lease.docx'));
  await screen.findByRole('button', {name: 'Try again'});

  failing = false;
  fireEvent.click(button('Try again'));

  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  expect(screen.getByRole<HTMLInputElement>('searchbox').value).toBe('');
});

test('moves focus to the search box if success removes the focused control', async () => {
  const upload = later();
  await openLibrary(async () => upload.answer);
  fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'zz'}});
  chooseFiles(wordFile('Lease.docx'));
  const clearSearch = screen.getByText<HTMLButtonElement>('Clear search');
  clearSearch.focus();
  expect(hasFocus(clearSearch)).toBe(true);

  upload.send(createdTemplate('Lease', 1));

  await waitFor(() =>
    expect(hasFocus(screen.getByRole('searchbox'))).toBe(true),
  );
});

test('gives an upload sixty seconds', async () => {
  await openLibrary(noAnswer);
  vi.useFakeTimers();
  chooseFiles(wordFile('Lease.docx'));

  await act(() => vi.advanceTimersByTimeAsync(59_999));
  expect(screen.getByRole('progressbar')).toBeDefined();

  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(
    screen.getByText("Couldn't confirm the upload of Lease.docx."),
  ).toBeDefined();
});

test('keeps an upload running when the gallery unmounts', async () => {
  const {requests, unmount} = await openLibrary(noAnswer);
  chooseFiles(wordFile('Lease.docx'));
  const sent = await uploads(requests);

  unmount();

  expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([false]);
});

const limit = 10 * 1024 * 1024;

test.each([
  {
    refused: 'several files',
    files: [wordFile('a.docx'), wordFile('b.docx'), wordFile('c.docx')],
    title: "Couldn't upload 3 files.",
    reason: 'Upload one file at a time.',
    action: 'Choose a file',
  },
  {
    refused: 'another format',
    files: [wordFile('old.doc')],
    title: "Couldn't upload old.doc.",
    reason:
      'Only Word files ending in .docx or .dotx can be uploaded. For another Word format, save a copy as .docx first.',
    action: 'Choose another file',
  },
  {
    refused: 'a file one byte over 10 MB',
    files: [wordFile('big.docx', limit + 1)],
    title: "Couldn't upload big.docx.",
    reason:
      'The file is over 10 MB. Reduce its size, for example by compressing its pictures in Word.',
    action: 'Choose another file',
  },
])('refuses $refused at once', async ({files, title, reason, action}) => {
  const {requests} = await openLibrary(noAnswer);

  chooseFiles(...files);

  expect(screen.getByText(title)).toBeDefined();
  expect(screen.getByText(reason)).toBeDefined();
  expect(button(action)).toBeDefined();
  expect(await uploads(requests)).toHaveLength(0);
});

test.each([wordFile('exactly.docx', limit), wordFile('UPPER.DOTX')])(
  'sends $name',
  async (file) => {
    const {requests} = await openLibrary(noAnswer);

    chooseFiles(file);

    expect(await uploads(requests)).toHaveLength(1);
  },
);

test.each([
  ['old.doc', wordFile('\u05d0.doc')],
  ['a large file', wordFile('\u05d0.docx', limit + 1)],
])('keeps the name of a refused file apart: %s', async (_case, file) => {
  await openLibrary(vi.fn());

  chooseFiles(file);

  const title = `Couldn't upload \u2068${file.name}\u2069.`;
  expect(await screen.findByText(title)).toBeDefined();
});
