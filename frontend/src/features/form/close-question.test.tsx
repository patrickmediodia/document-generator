// @vitest-environment jsdom

import {act, fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {later, refusal} from '../templates/api-answers.test-helper';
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

const address = `/templates/${templateId}`;
const fields = [text('Client'), text('Total'), checkbox('Paid', true)];

const save = vi.fn<() => void>();

beforeEach(() => {
  Object.assign(URL, {
    createObjectURL: () => 'blob:document',
    revokeObjectURL: vi.fn<(url: string) => void>(),
  });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(
    save.mockClear(),
  );
});

afterEach(async () => {
  await resetApp();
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

function close() {
  // Role queries are slow with two layers on the page.
  fireEvent.click(screen.getByLabelText('Close'));
}

async function question() {
  return screen.findByRole('dialog', {name: 'Close without saving?'});
}

async function answer(label: 'Keep editing' | 'Discard answers') {
  fireEvent.click(
    await within(await question()).findByRole('button', {name: label}),
  );
}

async function expectClosed() {
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(window.location.pathname).toBe('/');
}

function expectNoQuestion() {
  expect(screen.queryByText('Close without saving?')).toBeNull();
}

/** Whether the browser would ask before the page is closed. */
function asksBeforeLeaving() {
  const leaving = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(leaving);
  return leaving.defaultPrevented;
}

async function download() {
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('Offer.docx downloaded.');
}

test('closes at once when nothing has changed', async () => {
  await openForm();
  expect(asksBeforeLeaving()).toBe(false);

  close();

  expectNoQuestion();
  await expectClosed();
});

test('closes at once when a change has been taken back', async () => {
  await openForm();
  write('Client', 'Ada');
  fireEvent.click(screen.getByRole('checkbox', {name: 'Paid'}));
  write('Client', '');
  fireEvent.click(screen.getByRole('checkbox', {name: 'Paid'}));
  expect(asksBeforeLeaving()).toBe(false);

  close();

  expectNoQuestion();
  await expectClosed();
});

test('asks in the plan’s words, with Keep editing in focus', async () => {
  await openForm();
  write('Client', 'Ada');
  expect(asksBeforeLeaving()).toBe(true);

  close();

  const dialog = await question();
  expect(
    within(dialog).getByText(
      'Your answers in "Offer" will be lost. Download the document first to keep them.',
    ),
  ).toBeDefined();
  const buttons = await within(dialog).findAllByRole('button');
  expect(buttons.map((button) => button.textContent)).toStrictEqual([
    'Discard answers',
    'Keep editing',
  ]);
  const keep = within(dialog).getByRole('button', {name: 'Keep editing'});
  await waitFor(() => expect(hasFocus(keep)).toBe(true));
  expect(window.location.pathname).toBe(address);
});

test('has no moment in which Discard answers takes a key', async () => {
  await openForm();
  write('Client', 'Ada');

  close();

  const keep = screen.getByText('Keep editing', {selector: 'button'});
  expect(hasFocus(keep)).toBe(true);
});

test('keeps the text and returns to the field used last', async () => {
  await openForm();
  textbox('Total').focus();
  write('Total', '12');
  screen.getByLabelText('Close').focus();

  close();
  await answer('Keep editing');

  await waitFor(() => expect(hasFocus(textbox('Total'))).toBe(true));
  expect(textbox('Total').value).toBe('12');
  expectNoQuestion();
});

test('takes Escape as keep editing', async () => {
  await openForm();
  write('Client', 'Ada');
  close();

  fireEvent.keyDown(await question(), {key: 'Escape'});

  await waitFor(expectNoQuestion);
  // The page is hidden from queries until the dialog has let go.
  await waitFor(() => expect(textbox('Client').value).toBe('Ada'));
});

test('forgets the answers on discard, and opens empty again', async () => {
  await openForm();
  write('Client', 'Ada');
  close();

  await answer('Discard answers');

  await expectClosed();
  expect(asksBeforeLeaving()).toBe(false);
  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  expect(textbox('Client').value).toBe('');
});

test('opens empty when it is reopened while the drawer slides away', async () => {
  await openForm();
  write('Client', 'Ada');
  close();
  await answer('Discard answers');

  await goTo(address);

  await waitFor(() => expect(textbox('Client').value).toBe(''));
});

test('closes freely after a download, and asks again after a change', async () => {
  await openForm();
  write('Client', 'Ada');
  write('Total', '12');
  await download();
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
  write('Client', 'Grace');
  expect(asksBeforeLeaving()).toBe(true);
  write('Client', 'Ada');
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));

  close();

  expectNoQuestion();
  await expectClosed();
});

test('a partial download leaves the answers unsaved', async () => {
  await openForm(
    library(
      fields,
      () =>
        new Response('part', {
          status: 206,
          headers: documentResponse().headers,
        }),
    ),
  );
  write('Client', 'Ada');
  write('Total', '12');

  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));

  await screen.findByText("Couldn't make the document.");
  expect(save).not.toHaveBeenCalled();
  close();
  await expect(question()).resolves.toBeDefined();
});

test('asks when an answer is taken back after a download', async () => {
  await openForm();
  write('Client', 'Ada');
  write('Total', '12');
  await download();
  write('Total', '');

  close();

  await expect(question()).resolves.toBeDefined();
});

test('asks about a date typed in part', async () => {
  await openForm(library([date('Start')]));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  Object.defineProperty(start, 'validity', {value: {badInput: true}});
  fireEvent.keyUp(start, {key: '1'});
  expect(screen.queryByText('Enter a real date, or clear it')).toBeNull();

  close();

  await expect(question()).resolves.toBeDefined();
});

test('asks while a document is made, and cancels it on discard', async () => {
  let signal: AbortSignal | undefined;
  await openForm(
    library(
      fields,
      async (sent) =>
        new Promise(() => {
          signal = sent.signal;
        }),
    ),
  );
  write('Client', 'Ada');
  write('Total', '12');
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));

  close();
  await answer('Discard answers');

  expect(signal?.aborted).toBe(true);
  await expectClosed();
});

function downloadAndClose() {
  const word = screen.getByRole('button', {name: 'Download Word file'});
  const leave = screen.getByLabelText('Close');
  act(() => {
    word.click();
    leave.click();
  });
}

test('asks on an immediate close when a download needs no confirmation', async () => {
  const held = later();
  await openForm(library([checkbox('Paid')], () => held.answer));

  downloadAndClose();

  await answer('Keep editing');
  expect(asksBeforeLeaving()).toBe(true);
});

test('closes immediately when only blank fields would need confirmation', async () => {
  await openForm();

  downloadAndClose();

  expect(asksBeforeLeaving()).toBe(false);
  await expectClosed();
});

test('asks while a document of an untouched form is made', async () => {
  await openForm(
    library(
      [checkbox('Paid')],
      async () =>
        new Promise(() => {
          // Never answers.
        }),
    ),
  );
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));

  close();

  await expect(question()).resolves.toBeDefined();
});

/** How a request for a document can end. */
const endings = {
  arrives: () => documentResponse(),
  'is refused': () =>
    Response.json({code: 'refused', message: 'No.'}, {status: 422}),
  'gets no answer': () => Response.error(),
  'finds the template deleted': () =>
    Response.json(
      {code: 'template_not_found', message: 'Gone.'},
      {status: 404},
    ),
};

/**
 * Opens a form and asks for its document, which ends only when the returned
 * function is called.
 */
async function startDownload(form = fields) {
  let end!: (ending: keyof typeof endings) => Promise<void>;
  await openForm(
    library(form, async () => {
      const ending = await new Promise<keyof typeof endings>((resolve) => {
        end = async (name) => {
          await act(async () => {
            resolve(name);
            await Promise.resolve();
          });
        };
      });
      return endings[ending]();
    }),
  );
  async function send() {
    fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
    await waitFor(() => expect(end).toBeDefined());
  }
  return {send, end: async (name: keyof typeof endings) => end(name)};
}

/** Answers both text fields, asks for the document and then to close. */
async function closeWhileMade() {
  const made = await startDownload();
  write('Client', 'Ada');
  textbox('Total').focus();
  write('Total', '12');
  await made.send();
  close();
  return made;
}

/** The text that a screen reader reads with a dialog. */
function description(dialog: HTMLElement) {
  const id = dialog.getAttribute('aria-describedby') ?? '';
  return document.getElementById(id)?.textContent;
}

const usual =
  'Your answers in "Offer" will be lost. Download the document first to keep them.';

test('says that closing stops the document being made', async () => {
  await closeWhileMade();

  expect(description(await question())).toBe(
    'Your document is still being made. Closing stops it, and your answers in "Offer" will be lost.',
  );
  await expect(
    within(await question()).findByRole('button', {name: 'Discard answers'}),
  ).resolves.toBeDefined();
});

test('speaks of no answers for the document of an untouched form', async () => {
  const made = await startDownload([checkbox('Paid')]);
  await made.send();

  close();

  expect(description(await question())).toBe(
    'Your document is still being made. Closing stops it.',
  );
  const buttons = await within(await question()).findAllByRole('button');
  expect(buttons.map((button) => button.textContent)).toStrictEqual([
    'Stop and close',
    'Keep editing',
  ]);
});

test('lets the question go when the document arrives', async () => {
  const made = await closeWhileMade();
  await question();

  await made.end('arrives');

  await waitFor(expectNoQuestion);
  await screen.findByText('Offer.docx downloaded.');
  await waitFor(() => expect(hasFocus(textbox('Total'))).toBe(true));
  expect(window.location.pathname).toBe(address);
});

test('goes back to the form when the document arrives after a move', async () => {
  const made = await startDownload();
  write('Client', 'Ada');
  write('Total', '12');
  await made.send();
  await goTo('/');
  await question();

  await made.end('arrives');

  await waitFor(() => expect(window.location.pathname).toBe(address));
  await waitFor(expectNoQuestion);
});

test('asks about what was typed while the document was made', async () => {
  const made = await startDownload();
  write('Client', 'Ada');
  write('Total', '12');
  await made.send();
  write('Client', 'Grace');
  await made.end('arrives');
  await screen.findByText('Offer.docx downloaded.');

  close();

  await expect(question()).resolves.toBeDefined();
});

test.each(['is refused', 'gets no answer'] as const)(
  'asks in the usual words when the download %s',
  async (ending) => {
    const made = await closeWhileMade();
    await question();

    await made.end(ending);

    await waitFor(async () =>
      expect(description(await question())).toBe(usual),
    );
  },
);

test('leaves out the download when it finds the template deleted', async () => {
  const made = await closeWhileMade();
  await question();

  await made.end('finds the template deleted');

  await waitFor(async () =>
    expect(description(await question())).toBe(
      'Your answers in "Offer" will be lost.',
    ),
  );
});

test.each(['is refused', 'gets no answer'] as const)(
  'lets the question go when an untouched form’s download %s',
  async (ending) => {
    const made = await startDownload([checkbox('Paid')]);
    await made.send();
    close();
    await question();

    await made.end(ending);

    await waitFor(expectNoQuestion);
    expect(window.location.pathname).toBe(address);
  },
);

test('describes the questions before a download and a clear', async () => {
  await openForm();
  write('Client', 'Ada');

  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  const blank = await screen.findByRole('dialog', {
    name: 'Download with 1 blank field?',
  });
  expect(description(blank)).toBe('These will be empty in the document:');
  fireEvent.click(within(blank).getByRole('button', {name: 'Keep editing'}));

  fireEvent.click(await screen.findByRole('button', {name: 'Clear answers'}));
  const clear = await screen.findByRole('dialog', {name: 'Clear all answers?'});
  expect(description(clear)).toBe(
    "Fields go back to what the template has, or to empty. You can't undo this.",
  );
});

test('leaves out the download when the template is deleted', async () => {
  await openForm(
    library(fields, () =>
      Response.json(
        {code: 'template_not_found', message: 'Gone.'},
        {status: 404},
      ),
    ),
  );
  write('Client', 'Ada');
  write('Total', '12');
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('"Offer" was deleted for good.');

  fireEvent.click(screen.getByRole('link', {name: 'Back to templates'}));

  const dialog = await question();
  expect(
    within(dialog).getByText('Your answers in "Offer" will be lost.'),
  ).toBeDefined();
  await answer('Discard answers');
  await expectClosed();
  expect(asksBeforeLeaving()).toBe(false);
});

test('offers the download again once a binned template is restored', async () => {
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
  write('Client', 'Ada');
  write('Total', '12');
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('This template is in the recycle bin.');
  isBinned = false;
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('Offer.docx downloaded.');
  write('Client', 'Grace');

  await goTo('/');

  const dialog = await question();
  expect(
    within(dialog).getByText(/Download the document first to keep them\./u),
  ).toBeDefined();
});

test('asks on an address for the gallery, and goes back on keep editing', async () => {
  renderApp(library(fields));
  await screen.findByRole('link', {name: 'Offer'});
  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  write('Client', 'Ada');
  const go = vi.spyOn(window.history, 'go');

  await goTo('/');
  await answer('Keep editing');

  await waitFor(() => expect(window.location.pathname).toBe(address));
  expect(go).not.toHaveBeenCalledWith(0);
  expect(textbox('Client').value).toBe('Ada');
  expectNoQuestion();
});

test('asks on another template’s address, and opens it on discard', async () => {
  const other = '6f2b7c1e-0000-4000-8000-000000000002';
  const api = library(fields);
  await openForm((request, init) =>
    request === `GET /api/templates/${other}`
      ? templateResponse([text('Client')], 'Invoice')
      : api(request, init),
  );
  write('Client', 'Ada');

  await goTo(`/templates/${other}`);
  expect(screen.queryByText('Invoice', {selector: 'h1'})).toBeNull();
  await answer('Discard answers');

  await screen.findByText('Invoice', {selector: 'h1'});
  expect(textbox('Client').value).toBe('');
  close();
  await expectClosed();
});

function bringPageBack() {
  act(() => {
    window.dispatchEvent(
      new PageTransitionEvent('pageshow', {persisted: true}),
    );
  });
}

async function reloadWith(respond: () => Response | Promise<Response>) {
  const api = library(fields);
  let restored = false;
  await openForm((request, init) =>
    restored && request === `GET /api/templates/${templateId}`
      ? respond()
      : api(request, init),
  );
  restored = true;
  bringPageBack();
}

test('shows a deletion when the browser brings the page back', async () => {
  await reloadWith(() => refusal(404, 'Gone.', 'template_not_found'));

  await expect(
    screen.findByText('This template was deleted for good'),
  ).resolves.toBeDefined();
});

test('keeps the previous template hidden after a bad reload and during retry', async () => {
  const retry = later();
  let failed = false;
  await reloadWith(() => {
    if (failed) {
      return retry.answer;
    }
    failed = true;
    return Response.json({});
  });
  await screen.findByText("Couldn't load this template");

  fireEvent.click(screen.getByRole('button', {name: 'Try again'}));

  await screen.findByText('Loading template…');
  expect(screen.queryByRole('textbox', {name: 'Client'})).toBeNull();
  retry.send(templateResponse([text('Name')], 'Invoice'));
  await expect(
    screen.findByText('Invoice', {selector: 'h1'}),
  ).resolves.toBeDefined();
});

test('forgets the answers when the browser brings the page back', async () => {
  await openForm();
  write('Client', 'Ada');

  bringPageBack();

  await screen.findByText('Offer', {selector: 'h1'});
  await waitFor(() => expect(textbox('Client').value).toBe(''));
});
