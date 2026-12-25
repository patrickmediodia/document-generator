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
const fields = [text('Client'), text('Total'), checkbox('Paid', true)];

beforeEach(() => {
  Object.assign(URL, {
    createObjectURL: () => 'blob:document',
    revokeObjectURL: vi.fn<(url: string) => void>(),
  });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {
    // Nothing is saved.
  });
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
  expect(window.location.hash).toBe('#/');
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
  expect(window.location.hash).toBe(address);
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
  let signal: AbortSignal | null | undefined;
  await openForm(
    library(
      fields,
      async (init) =>
        new Promise(() => {
          signal = init.signal;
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

test('keeps asking when the download ends under the question', async () => {
  let send!: (response: Response) => void;
  await openForm(
    library(
      fields,
      async () =>
        new Promise((resolve) => {
          send = resolve;
        }),
    ),
  );
  write('Client', 'Ada');
  write('Total', '12');
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  close();
  await question();

  await act(async () => {
    send(documentResponse());
    await Promise.resolve();
  });
  await waitFor(() => expect(asksBeforeLeaving()).toBe(false));
  await answer('Discard answers');

  await expectClosed();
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
  await screen.findByText('This template was deleted.');

  fireEvent.click(screen.getByRole('link', {name: 'Back to templates'}));
  await goTo('#/');

  const dialog = await question();
  expect(
    within(dialog).getByText('Your answers in "Offer" will be lost.'),
  ).toBeDefined();
  await answer('Discard answers');
  await expectClosed();
  expect(asksBeforeLeaving()).toBe(false);
});

test('asks on an address for the gallery, and goes back on keep editing', async () => {
  renderApp(library(fields));
  await screen.findByRole('link', {name: 'Offer'});
  await goTo(address);
  await screen.findByText('Offer', {selector: 'h1'});
  write('Client', 'Ada');
  const go = vi.spyOn(window.history, 'go');

  await goTo('#/');
  await answer('Keep editing');

  await waitFor(() => expect(window.location.hash).toBe(address));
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

  await goTo(`#/templates/${other}`);
  expect(screen.queryByText('Invoice', {selector: 'h1'})).toBeNull();
  await answer('Discard answers');

  await screen.findByText('Invoice', {selector: 'h1'});
  expect(textbox('Client').value).toBe('');
});

test('forgets the answers when the browser brings the page back', async () => {
  await openForm();
  write('Client', 'Ada');

  act(() => {
    window.dispatchEvent(
      new PageTransitionEvent('pageshow', {persisted: true}),
    );
  });

  await screen.findByText('Offer', {selector: 'h1'});
  await waitFor(() => expect(textbox('Client').value).toBe(''));
});
