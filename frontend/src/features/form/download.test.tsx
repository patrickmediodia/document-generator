// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {hasFocus} from '../templates/gallery.test-helper';
import {
  checkbox,
  date,
  documentResponse,
  goTo,
  library,
  renderApp,
  resetApp,
  templateId,
  templateResponse,
  text,
} from './form.test-helper';

const address = `#/templates/${templateId}`;
const fields = [text('Client'), text('Total'), checkbox('Paid')];
/** What the browser was asked to save. */
const saved: {name: string; file: Blob}[] = [];

beforeEach(() => {
  saved.length = 0;
  let file = new Blob();
  Object.assign(URL, {
    createObjectURL: (blob: Blob) => {
      file = blob;
      return 'blob:document';
    },
    revokeObjectURL: vi.fn<(url: string) => void>(),
  });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(
    function click(this: HTMLAnchorElement) {
      saved.push({name: this.download, file});
    },
  );
});

afterEach(() => {
  resetApp();
  vi.restoreAllMocks();
});

async function openForm(api = library(fields)) {
  const page = renderApp(api, address);
  await screen.findByText('Offer', {selector: 'h1'});
  return page;
}

function textbox(name: string) {
  return screen.getByRole<HTMLTextAreaElement>('textbox', {name});
}

function write(name: string, value: string) {
  fireEvent.change(textbox(name), {target: {value}});
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

function press(name: string) {
  const pressed = button(name);
  pressed.focus();
  fireEvent.click(pressed);
}

function fillIn() {
  write('Client', 'Ada');
  write('Total', '12');
}

/** What a request sent. */
function sentAnswers(init: RequestInit | undefined): unknown {
  const body = init?.body;
  return typeof body === 'string' ? JSON.parse(body) : undefined;
}

/** Whether the browser would ask before the page is closed. */
function asksBeforeLeaving() {
  const leaving = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(leaving);
  return leaving.defaultPrevented;
}

async function downloaded() {
  await screen.findByText('Offer.docx downloaded.');
}

test('saves the bytes that came, under the template’s name', async () => {
  const {fetch} = await openForm(
    library(fields, () => documentResponse('PK document')),
  );
  fillIn();

  press('Download Word file');
  await downloaded();

  expect(saved.map(({name}) => name)).toStrictEqual(['Offer.docx']);
  await expect(saved[0]?.file.text()).resolves.toBe('PK document');
  expect(sentAnswers(fetch.mock.lastCall?.[1])).toStrictEqual({
    answers: {'name:Client': 'Ada', 'name:Total': '12'},
  });
  expect(textbox('Client').value).toBe('Ada');
  expect(
    screen.getByText(
      /Find it in your browser's downloads\. Your answers are still here/u,
    ),
  ).toBeDefined();
});

test('counts the blank fields, leaving checkboxes out', async () => {
  await openForm();
  expect(screen.getByText('2 blank fields')).toBeDefined();

  write('Client', '   ');
  expect(screen.getByText('2 blank fields')).toBeDefined();

  write('Client', 'Ada');
  expect(screen.getByText('1 blank field')).toBeDefined();

  write('Total', '12');
  expect(screen.getByText('No blank fields')).toBeDefined();
});

test('lists the blank fields, and goes to the first on keep editing', async () => {
  const {fetch} = await openForm();

  press('Download Word file');

  const dialog = await screen.findByRole('dialog', {
    name: 'Download with 2 blank fields?',
  });
  const items = await within(dialog).findAllByRole('listitem');
  expect(items.map((item) => item.textContent)).toStrictEqual([
    'Client',
    'Total',
  ]);
  const keep = await within(dialog).findByRole('button', {
    name: 'Keep editing',
  });
  await waitFor(() => expect(hasFocus(keep)).toBe(true));

  fireEvent.click(keep);

  await waitFor(() => expect(hasFocus(textbox('Client'))).toBe(true));
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('returns to the Download button on Escape', async () => {
  await openForm();
  press('Download Word file');
  const dialog = await screen.findByRole('dialog', {name: /^Download with/u});

  fireEvent.keyDown(dialog, {key: 'Escape'});

  await waitFor(() =>
    expect(hasFocus(button('Download Word file'))).toBe(true),
  );
  expect(saved).toStrictEqual([]);
});

test('downloads with blanks once it is confirmed', async () => {
  await openForm();
  write('Total', '12');
  press('Download Word file');
  const dialog = await screen.findByRole('dialog', {
    name: 'Download with 1 blank field?',
  });

  fireEvent.click(
    await within(dialog).findByRole('button', {name: 'Download'}),
  );

  await downloaded();
  expect(saved).toHaveLength(1);
});

test('sends nothing while a field is wrong, and goes to it', async () => {
  const {fetch} = await openForm(
    library([text('Client'), text('Notes'), date('Start')]),
  );
  write('Notes', 'a'.repeat(10_001));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  Object.defineProperty(start, 'validity', {value: {badInput: true}});
  fireEvent.blur(start);

  press('Download Word file');

  expect(screen.getByText('Check 2 fields.')).toBeDefined();
  expect(
    screen.getByText('Correct the marked fields, then download again.'),
  ).toBeDefined();
  expect(hasFocus(textbox('Notes'))).toBe(true);
  expect(screen.queryByRole('dialog', {name: /^Download with/u})).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(2);

  write('Notes', '');
  expect(screen.queryByText('Check 2 fields.')).toBeNull();
});

test('keeps focus on a button that waits, while fields stay open', async () => {
  let answer!: (response: Response) => void;
  const {fetch, announce} = await openForm(
    library(
      fields,
      async () =>
        new Promise((resolve) => {
          answer = resolve;
        }),
    ),
  );
  fillIn();

  press('Download Word file');

  const waiting = button('Preparing…');
  expect(hasFocus(waiting)).toBe(true);
  expect(waiting.getAttribute('aria-disabled')).toBe('true');
  fireEvent.click(waiting);
  expect(fetch).toHaveBeenCalledTimes(3);
  expect(announce).toHaveBeenCalledWith('Preparing…', expect.anything());
  write('Client', 'Grace');

  answer(documentResponse());
  await downloaded();

  expect(textbox('Client').value).toBe('Grace');
  // The file that was saved does not hold the later answer.
  expect(asksBeforeLeaving()).toBe(true);
});

test.each([
  [
    'the API’s message',
    () =>
      Response.json(
        {code: 'server_busy', message: 'Too many at once.'},
        {status: 503},
      ),
    'Too many at once.',
  ],
  [
    'that no answer came',
    () => Promise.reject(new TypeError('lost')),
    "The app didn't respond. Your answers are still here.",
  ],
])('after a failure says %s, and tries again', async (_name, fail, reason) => {
  let respond: () => Response | Promise<Response> = fail;
  const {fetch} = await openForm(library(fields, () => respond()));
  fillIn();
  press('Download Word file');
  await screen.findByText("Couldn't make the document.");
  expect(screen.getByText(reason)).toBeDefined();
  expect(screen.queryByText('Offer.docx downloaded.')).toBeNull();
  expect(textbox('Client').value).toBe('Ada');
  expect(saved).toStrictEqual([]);

  respond = () => documentResponse();
  press('Try again');
  await downloaded();

  expect(sentAnswers(fetch.mock.lastCall?.[1])).toStrictEqual({
    answers: {'name:Client': 'Ada', 'name:Total': '12'},
  });
});

test('removes an old result when an answer changes', async () => {
  await openForm();
  fillIn();
  press('Download Word file');
  await downloaded();

  write('Client', 'Grace');

  expect(screen.queryByText('Offer.docx downloaded.')).toBeNull();
});

test('says that the template is gone, and forgets its answers', async () => {
  await openForm(
    library(fields, () =>
      Response.json(
        {code: 'template_not_found', message: 'Gone.'},
        {status: 404},
      ),
    ),
  );
  fillIn();

  press('Download Word file');

  await screen.findByText('This template was deleted.');
  expect(
    screen.getByText(/Copy any answers you need before you leave\./u),
  ).toBeDefined();
  expect(textbox('Client').value).toBe('Ada');
  expect(
    screen.getByRole('link', {name: 'Back to templates'}).getAttribute('href'),
  ).toBe('#/');

  await goTo('#/');
  await screen.findByRole('link', {name: 'Offer'});

  expect(screen.queryByText('Unfinished')).toBeNull();
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
});

test('says that a template in the recycle bin was deleted', async () => {
  await openForm(
    library(fields, () =>
      Response.json(
        {code: 'template_in_recycle_bin', message: 'Binned.'},
        {status: 404},
      ),
    ),
  );
  fillIn();

  press('Download Word file');

  await screen.findByText('This template was deleted.');
  expect(textbox('Client').value).toBe('Ada');
});

test('keeps the answers of a template that was restored meanwhile', async () => {
  let isBinned = true;
  await openForm(
    library(fields, () =>
      isBinned
        ? Response.json(
            {code: 'template_in_recycle_bin', message: 'Binned.'},
            {status: 404},
          )
        : documentResponse(),
    ),
  );
  fillIn();
  press('Download Word file');
  await screen.findByText('This template was deleted.');
  isBinned = false;
  press('Download Word file');
  await downloaded();
  write('Client', 'Grace');

  await goTo('#/');

  await expect(screen.findByText('Unfinished')).resolves.toBeDefined();
});

test('keeps the answers when a download fails again after a deletion', async () => {
  let requests = 0;
  await openForm(
    library(fields, () => {
      requests += 1;
      if (requests > 1) {
        throw new TypeError('No answer');
      }
      return Response.json(
        {code: 'template_not_found', message: 'Gone.'},
        {status: 404},
      );
    }),
  );
  fillIn();
  press('Download Word file');
  await screen.findByText('This template was deleted.');

  press('Download Word file');

  await screen.findByText(/Your answers are still here/u);
  // Lets every effect of that answer run before the answers are read.
  await act(async () => {
    await Promise.resolve();
  });
  expect(textbox('Client').value).toBe('Ada');
  expect(textbox('Total').value).toBe('12');
});

test('keeps answers, and marks the card until they are downloaded', async () => {
  await openForm();
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
  fillIn();
  expect(asksBeforeLeaving()).toBe(true);

  await goTo('#/');
  await screen.findByText('Unfinished');
  expect(asksBeforeLeaving()).toBe(true);
  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  expect(textbox('Client').value).toBe('Ada');

  press('Download Word file');
  await downloaded();
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
  write('Client', 'Grace');
  expect(asksBeforeLeaving()).toBe(true);
  write('Client', 'Ada');
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));

  await goTo('#/');
  await screen.findByRole('link', {name: 'Offer'});
  expect(screen.queryByText('Unfinished')).toBeNull();
});

test('clears the answers only once it is confirmed', async () => {
  await openForm();
  expect(screen.queryByRole('button', {name: 'Clear answers'})).toBeNull();
  write('Total', '12');

  press('Clear answers');
  const dialog = await screen.findByRole('dialog', {
    name: 'Clear all answers?',
  });
  expect(
    within(dialog).getByText(
      "You can't undo this. The template isn't affected.",
    ),
  ).toBeDefined();
  const cancel = await within(dialog).findByRole('button', {name: 'Cancel'});
  await waitFor(() => expect(hasFocus(cancel)).toBe(true));
  fireEvent.click(cancel);
  // The page is hidden from queries while a dialog is open.
  await waitFor(() => expect(textbox('Total').value).toBe('12'));

  press('Clear answers');
  // A dialog opened right after another is hidden from queries for a moment.
  const again = await screen.findByRole('dialog', {
    name: 'Clear all answers?',
  });
  fireEvent.click(await within(again).findByRole('button', {name: 'Clear'}));

  await waitFor(() => expect(textbox('Total').value).toBe(''));
  await waitFor(() => expect(hasFocus(textbox('Client'))).toBe(true));
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
});

test('forgets the answers of a template that is deleted', async () => {
  const api = library(fields);
  await openForm((request, init) =>
    request === `DELETE /api/templates/${templateId}`
      ? new Response(null, {status: 204})
      : api(request, init),
  );
  fillIn();
  await goTo('#/');

  fireEvent.click(await screen.findByRole('button', {name: 'Delete Offer'}));
  fireEvent.click(await screen.findByRole('button', {name: 'Delete'}));

  await screen.findByText('Offer deleted.');
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
});

test('does nothing with a document that arrives after leaving', async () => {
  let answer!: (response: Response) => void;
  await openForm(
    library(
      fields,
      async () =>
        new Promise((resolve) => {
          answer = resolve;
        }),
    ),
  );
  fillIn();
  press('Download Word file');
  await goTo('#/');

  await act(async () => {
    answer(documentResponse());
    await Promise.resolve();
  });
  await screen.findByRole('link', {name: 'Offer'});

  expect(saved).toStrictEqual([]);
  expect(screen.getByText('Unfinished')).toBeDefined();
});

test('gives up on a document after 60 seconds', async () => {
  await openForm(
    library(
      fields,
      async (init) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener('abort', () =>
            reject(new DOMException('Aborted', 'AbortError')),
          );
        }),
    ),
  );
  fillIn();
  vi.useFakeTimers();
  press('Download Word file');

  await act(() => vi.advanceTimersByTimeAsync(59_999));
  expect(screen.queryByText("Couldn't make the document.")).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(1));

  expect(screen.getByText("Couldn't make the document.")).toBeDefined();
});

test('shows an answer as text, whatever it holds', async () => {
  await openForm(() => templateResponse([text('<img src=x onerror=alert()>')]));

  expect(textbox('<img src=x onerror=alert()>')).toBeDefined();
  expect(screen.queryByRole('img')).toBeNull();
});

test('sends nothing with a year of fewer than four digits', async () => {
  const {fetch} = await openForm(library([date('Start')]));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  fireEvent.change(start, {target: {value: '0026-01-05'}});
  // A click on a button leaves the field first, as a browser does it.
  fireEvent.blur(start);

  press('Download Word file');

  expect(screen.getByText('Check 1 field.')).toBeDefined();
  expect(screen.getByText('Enter the year with four digits')).toBeDefined();
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('closes the success message, and returns to Download', async () => {
  await openForm();
  fillIn();
  press('Download Word file');
  await downloaded();

  press('Dismiss');

  expect(screen.queryByText('Offer.docx downloaded.')).toBeNull();
  expect(hasFocus(button('Download Word file'))).toBe(true);
});

test('says before deleting that unfinished answers go too', async () => {
  await openForm();
  const warning = /Your unfinished answers will be lost too\./u;
  await goTo('#/');
  fireEvent.click(await screen.findByRole('button', {name: 'Delete Offer'}));
  const untouched = await screen.findByRole('alertdialog');
  expect(within(untouched).queryByText(warning)).toBeNull();
  fireEvent.click(within(untouched).getByText('Cancel'));

  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  fillIn();
  await goTo('#/');
  fireEvent.click(await screen.findByRole('button', {name: 'Delete Offer'}));

  const started = await screen.findByRole('alertdialog');
  expect(within(started).getByText(warning)).toBeDefined();
});

const boxes = [
  checkbox('Insured', true),
  checkbox('Parking', true),
  checkbox('Remote'),
];

function box(name: string) {
  return screen.getByRole<HTMLInputElement>('checkbox', {name});
}

function ticks() {
  return ['Insured', 'Parking', 'Remote'].map((name) => box(name).checked);
}

test('starts with the template’s ticks, which are not answers', async () => {
  await openForm(library(boxes));

  expect(ticks()).toStrictEqual([true, true, false]);
  expect(screen.queryByRole('button', {name: 'Clear answers'})).toBeNull();
  expect(asksBeforeLeaving()).toBe(false);
  await goTo('#/');
  await screen.findByRole('link', {name: 'Offer'});
  expect(screen.queryByText('Unfinished')).toBeNull();
});

test('downloads a form of only untouched boxes, keeping its ticks', async () => {
  const {fetch} = await openForm(library(boxes));

  press('Download Word file');
  await downloaded();

  expect(screen.queryByRole('dialog', {name: /^Download with/u})).toBeNull();
  expect(sentAnswers(fetch.mock.lastCall?.[1])).toStrictEqual({
    answers: {'name:Insured': true, 'name:Parking': true},
  });
  expect(asksBeforeLeaving()).toBe(false);
});

test('keeps a box unticked through the gallery, and sends it so', async () => {
  const {fetch} = await openForm(library(boxes));
  fireEvent.click(box('Parking'));
  expect(asksBeforeLeaving()).toBe(true);

  await goTo('#/');
  await screen.findByText('Unfinished');
  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  expect(ticks()).toStrictEqual([true, false, false]);
  press('Download Word file');
  await downloaded();

  expect(sentAnswers(fetch.mock.lastCall?.[1])).toStrictEqual({
    answers: {'name:Insured': true, 'name:Parking': false},
  });
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
});

test('brings the ticks back on Clear answers', async () => {
  await openForm(library(boxes));
  fireEvent.click(box('Insured'));
  fireEvent.click(box('Remote'));

  press('Clear answers');
  const dialog = await screen.findByRole('dialog', {
    name: 'Clear all answers?',
  });
  fireEvent.click(await within(dialog).findByRole('button', {name: 'Clear'}));

  await waitFor(() => expect(ticks()).toStrictEqual([true, true, false]));
  expect(screen.queryByRole('button', {name: 'Clear answers'})).toBeNull();
});

test('promises no answers that were cleared during a download', async () => {
  let send: (file: Response) => void = () => undefined;
  await openForm(
    library(
      fields,
      () =>
        new Promise<Response>((resolve) => {
          send = resolve;
        }),
    ),
  );
  fillIn();
  write('Client', 'Ada');
  press('Download Word file');
  press('Clear answers');
  fireEvent.click(await screen.findByRole('button', {name: 'Clear'}));

  await act(async () => {
    send(documentResponse());
    await Promise.resolve();
  });

  await screen.findByText('Offer.docx downloaded.');
  expect(screen.getByText(/browser's downloads/u)).toBeDefined();
  expect(screen.queryByText(/still here/u)).toBeNull();
});
