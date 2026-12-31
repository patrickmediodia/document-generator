// @vitest-environment jsdom
/* The form's "Download PDF", and what both downloads share with it. */

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {later, noAnswer} from '@/lib/api-answers.test-helper';
import {hasFocus} from '../../templates/gallery.test-helper';
import {
  date,
  documentResponse,
  goTo,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '../form.test-helper';

const fields = [text('Client'), text('Total')];
const documentsPath = `/api/templates/${templateId}/documents`;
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

afterEach(async () => {
  await resetApp();
  vi.restoreAllMocks();
});

function pdfResponse(body = '%PDF-1.7 invented'): Response {
  return new Response(body, {
    headers: {
      'content-type': 'application/pdf',
      'content-disposition': 'attachment; filename="wrong.docx"',
    },
  });
}

function refusal(status: number, code: string, message: string): Response {
  return Response.json({code, message}, {status});
}

type MakePdf = (sent: Request) => Response | Promise<Response>;

async function openForm(
  makePdf: MakePdf = () => pdfResponse(),
  formFields = fields,
) {
  const page = renderApp(
    library(formFields, async (sent) => {
      const body: unknown = await sent.clone().json();
      return typeof body === 'object' &&
        body !== null &&
        'format' in body &&
        body.format === 'pdf'
        ? makePdf(sent)
        : documentResponse();
    }),
    `/templates/${templateId}`,
  );
  await screen.findByText('Offer', {selector: 'h1'});
  return page;
}

/** Opens a form whose documents arrive only when `finish` is called. */
async function openHeldForm(response: () => Response = () => pdfResponse()) {
  const file = later();
  const word = library(fields);
  renderApp(
    async (request, sent) =>
      request.startsWith('POST ') ? file.answer : word(request, sent),
    `/templates/${templateId}`,
  );
  await screen.findByText('Offer', {selector: 'h1'});
  return {finish: () => file.send(response())};
}

/** The paths that documents were asked for at, in order. */
async function asked(
  requests: ReturnType<typeof renderApp>['requests'],
): Promise<string[]> {
  return (await requests()).flatMap(({method, path}) =>
    method === 'POST' ? [path] : [],
  );
}

function textbox(name: string) {
  return screen.getByRole<HTMLTextAreaElement>('textbox', {name});
}

function write(name: string, value: string) {
  fireEvent.change(textbox(name), {target: {value}});
}

function fillIn() {
  write('Client', 'Ada');
  write('Total', '12');
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

async function question() {
  return screen.findByRole('dialog', {name: 'Close without saving?'});
}

async function discardAnswers() {
  fireEvent.click(
    await within(await question()).findByRole('button', {
      name: 'Discard answers',
    }),
  );
}

/** Whether the browser would ask before the page is closed. */
function asksBeforeLeaving() {
  const leaving = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(leaving);
  return leaving.defaultPrevented;
}

/** Clicks a button, as the first or a later click in quick succession. */
function press(name: string, clicks = 1) {
  const pressed = button(name);
  pressed.focus();
  fireEvent.click(pressed, {detail: clicks});
}

test('saves the PDF under the template’s name, and says so', async () => {
  const {requests} = await openForm(() => pdfResponse('%PDF-1.7 offer'));
  fillIn();

  press('Download PDF');

  await screen.findByText('Offer.pdf downloaded.');
  expect(
    screen.getByText('Lines and pages can differ slightly from Word.'),
  ).toBeDefined();
  expect(screen.queryByText(/Your answers are still here/u)).toBeNull();
  expect(saved.map(({name}) => name)).toStrictEqual(['Offer.pdf']);
  await expect(saved[0]?.file.text()).resolves.toBe('%PDF-1.7 offer');
  expect(await asked(requests)).toStrictEqual([documentsPath]);
  await expect((await requests()).at(-1)?.text()).resolves.toBe(
    '{"format":"pdf","answers":{"name:Client":"Ada","name:Total":"12"}}',
  );
});

test('asks about blank fields, then makes what was asked for', async () => {
  const {requests} = await openForm();

  press('Download PDF');
  const dialog = await screen.findByRole('dialog', {
    name: 'Download with 2 blank fields?',
  });
  expect(await asked(requests)).toStrictEqual([]);
  fireEvent.click(
    await within(dialog).findByRole('button', {name: 'Download'}),
  );

  await screen.findByText('Offer.pdf downloaded.');
  expect(await asked(requests)).toStrictEqual([documentsPath]);
});

test('sends nothing while a field is wrong', async () => {
  const {requests} = await openForm(undefined, [date('Start')]);
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  fireEvent.change(start, {target: {value: '0026-01-05'}});
  fireEvent.blur(start);

  press('Download PDF');

  await screen.findByText('Check 1 field.');
  expect(await asked(requests)).toStrictEqual([]);
});

test('makes one document at a time, and says that it is preparing', async () => {
  const pdf = later();
  const {announce, requests} = await openForm(async () => pdf.answer);
  fillIn();

  press('Download PDF');

  const preparing = await screen.findByRole('button', {name: 'Preparing…'});
  expect(preparing.getAttribute('aria-disabled')).toBe('true');
  const other = button('Download Word file');
  expect(other.getAttribute('aria-disabled')).toBe('true');
  expect(announce).toHaveBeenCalledWith('Preparing…', expect.anything());
  press('Preparing…');
  press('Download Word file');
  expect(await asked(requests)).toStrictEqual([documentsPath]);

  pdf.send(pdfResponse());
  await screen.findByText('Offer.pdf downloaded.');
  expect(button('Download PDF').getAttribute('aria-disabled')).toBeNull();
});

test.each([
  ['Download PDF', 'Offer.pdf downloaded.'],
  ['Download Word file', 'Offer.docx downloaded.'],
])('makes nothing more on the second click of %s', async (name, success) => {
  const {requests} = await openForm();
  fillIn();
  press(name);
  await screen.findByText(success);

  press(name, 2);

  expect(await asked(requests)).toHaveLength(1);
});

test.each(['Download PDF', 'Download Word file'])(
  'lets a held Enter press %s only once',
  async (name) => {
    await openForm();

    // The browser presses a button for each keydown that is not prevented.
    const first = fireEvent.keyDown(button(name), {key: 'Enter'});
    const held = fireEvent.keyDown(button(name), {key: 'Enter', repeat: true});

    expect([first, held]).toStrictEqual([true, false]);
  },
);

test('lets a held Enter press nothing in a question', async () => {
  await openForm();
  write('Client', 'Ada');
  press('Download PDF');
  const dialog = await screen.findByRole('dialog', {
    name: 'Download with 1 blank field?',
  });
  const stay = await within(dialog).findByRole('button', {
    name: 'Keep editing',
  });

  const held = fireEvent.keyDown(stay, {key: 'Enter', repeat: true});

  expect(held).toBe(false);
});

test.each([
  [
    422,
    'conversion_failed',
    "This document can't be made into a PDF here. Download the Word file and save it as a PDF in Word.",
  ],
  [
    503,
    'server_busy',
    'Many documents are being made just now. Try again in a minute.',
  ],
  [
    503,
    'converter_unavailable',
    "PDFs can't be made just now. The Word download still works.",
  ],
])(
  'says why there is no PDF after %i %s, and tries the PDF again',
  async (status, code, message) => {
    const {requests} = await openForm(() => refusal(status, code, message));
    fillIn();

    press('Download PDF');
    await screen.findByText("Couldn't make the PDF.");
    expect(screen.getByText(message)).toBeDefined();
    expect(saved).toStrictEqual([]);

    // The message comes back under the pointer, so a double click stops here.
    press('Try again', 2);
    expect(await asked(requests)).toStrictEqual([documentsPath]);
    press('Try again');
    expect(await asked(requests)).toStrictEqual([documentsPath, documentsPath]);
    await screen.findByText(message);

    press('Download Word file');
    await screen.findByText('Offer.docx downloaded.');
    expect((await asked(requests)).at(-1)).toBe(documentsPath);
  },
);

test.each([
  ['the connection is lost', () => Response.error()],
  ['a Word file comes instead', () => documentResponse()],
  ['the PDF is empty', () => pdfResponse('')],
  ['the type is absent', () => new Response(new Uint8Array([1]))],
  [
    'the file is partial',
    () =>
      new Response('part', {
        status: 206,
        headers: {'content-type': 'application/pdf'},
      }),
  ],
])('says that the app did not respond when %s', async (_name, makePdf) => {
  await openForm(makePdf);
  fillIn();

  press('Download PDF');

  await screen.findByText(
    "The app didn't respond. Your answers are still here.",
  );
  expect(saved).toStrictEqual([]);
});

test('gives up on a PDF when the drawer closes', async () => {
  let signal: AbortSignal | undefined;
  const pdf = later();
  await openForm(async (sent) => {
    signal = sent.signal;
    return pdf.answer;
  });
  fillIn();
  press('Download PDF');

  await goTo('/');
  await discardAnswers();
  await waitFor(() => expect(signal?.aborted).toBe(true));
  pdf.send(pdfResponse());

  await waitFor(() =>
    expect(screen.queryByText('Offer', {selector: 'h1'})).toBeNull(),
  );
  expect(saved).toStrictEqual([]);
});

test('says that closing stops a PDF that waits for its turn', async () => {
  await openForm(noAnswer);
  fillIn();
  press('Download PDF');

  await goTo('/');

  const dialog = await question();
  expect(
    within(dialog).getByText(
      'Your document is still being made. Closing stops it, and your answers in "Offer" will be lost.',
    ),
  ).toBeDefined();
});

test('lets the question go when the PDF arrives', async () => {
  const pdf = later();
  await openForm(async () => pdf.answer);
  fillIn();
  press('Download PDF');
  await goTo('/');
  await question();

  pdf.send(pdfResponse());

  await screen.findByText('Offer.pdf downloaded.');
  await waitFor(() =>
    expect(screen.queryByText('Close without saving?')).toBeNull(),
  );
  await waitFor(() =>
    expect(window.location.pathname).toBe(`/templates/${templateId}`),
  );
  expect(saved.map(({name}) => name)).toStrictEqual(['Offer.pdf']);
});

test('gives up the question about a PDF’s blank fields for closing', async () => {
  const {requests} = await openForm();
  write('Client', 'Ada');
  press('Download PDF');
  await screen.findByRole('dialog', {name: 'Download with 1 blank field?'});

  await goTo('/');

  const dialog = await question();
  expect(screen.queryByText('Download with 1 blank field?')).toBeNull();
  fireEvent.click(
    within(dialog).getByRole('button', {name: 'Keep editing', hidden: true}),
  );
  expect(screen.queryByText('Download with 1 blank field?')).toBeNull();
  expect(await asked(requests)).toStrictEqual([]);
});

test.each(['Download PDF', 'Download Word file'])(
  'shows a spinner on %s alone while its file is made',
  async (name) => {
    await openHeldForm();
    fillIn();

    press(name);

    const spinning = await screen.findAllByRole('progressbar', {hidden: true});
    expect(spinning).toHaveLength(1);
    expect(button('Preparing…').contains(spinning[0] ?? null)).toBe(true);
    expect(button('Preparing…').getAttribute('aria-disabled')).toBe('true');
  },
);

test.each([
  [
    'Download PDF',
    'Lines and pages can differ slightly from Word.',
    () => pdfResponse(),
  ],
  [
    'Download Word file',
    "Find it in your browser's downloads. Your answers are still here if you want to change something.",
    () => documentResponse(),
  ],
])(
  'says that %s lacks a change made meanwhile',
  async (name, usual, response) => {
    const {finish} = await openHeldForm(response);
    fillIn();
    press(name);
    write('Client', 'Grace');

    finish();

    await expect(
      screen.findByText(
        `${usual} This file doesn't include your latest changes.`,
      ),
    ).resolves.toBeDefined();
  },
);

test('says nothing of changes that were taken back', async () => {
  const {finish} = await openHeldForm();
  fillIn();
  press('Download PDF');
  write('Client', 'Grace');
  write('Client', 'Ada');

  finish();

  await expect(
    screen.findByText('Lines and pages can differ slightly from Word.'),
  ).resolves.toBeDefined();
});

test.each(['Download PDF', 'Download Word file'])(
  'keeps focus on %s when it is tried again with a click',
  async (name) => {
    let made = 0;
    const word = library(fields);
    renderApp((request, init) => {
      if (!request.startsWith('POST ')) {
        return word(request, init);
      }
      made += 1;
      return made === 1
        ? refusal(503, 'server_busy', 'Too many.')
        : new Promise<Response>(() => {
            // Never answers.
          });
    }, `/templates/${templateId}`);
    await screen.findByText('Offer', {selector: 'h1'});
    fillIn();
    press(name);
    await screen.findByText('Too many.');

    press('Try again');

    const waiting = await screen.findByRole('button', {name: 'Preparing…'});
    expect(hasFocus(waiting)).toBe(true);
  },
);

test('counts a PDF as a download of the answers', async () => {
  await openForm();
  fillIn();
  press('Download PDF');
  await screen.findByText('Offer.pdf downloaded.');

  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
});

test('closes the message of a PDF, and returns to its button', async () => {
  await openForm();
  fillIn();
  press('Download PDF');
  await screen.findByText('Offer.pdf downloaded.');

  press('Dismiss');

  await waitFor(() =>
    expect(screen.queryByText('Offer.pdf downloaded.')).toBeNull(),
  );
  expect(hasFocus(button('Download PDF'))).toBe(true);
});
