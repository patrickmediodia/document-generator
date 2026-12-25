// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';

import {
  checkbox,
  choice,
  date,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from './form.test-helper';

const address = `#/templates/${templateId}`;
const cities = ['Leeds', 'London', 'Paris'];
const terms = 'Thirty days.\nNo discount.';
const fields = [
  {...text('Terms'), start: terms},
  {...date('Signed'), start: '0950-03-01'},
  {...choice('Office', false, ...cities), start: 'London'},
  // Spelled unlike the option, as a template may have it.
  {...choice('City', true, ...cities), start: 'paris'},
  checkbox('Paid', true),
];
const starts = {
  'name:Terms': terms,
  'name:Signed': '0950-03-01',
  'name:Office': 'London',
  'name:City': 'paris',
  'name:Paid': true,
};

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

async function openForm(...given: Parameters<typeof library>[0]) {
  const page = renderApp(library(given.length > 0 ? given : fields), address);
  await screen.findByRole('heading', {level: 1, name: 'Offer'});
  return page;
}

function textbox(name: string) {
  return screen.getByRole<HTMLTextAreaElement>('textbox', {name});
}

function combobox(name: string) {
  return screen.getByRole<HTMLInputElement>('combobox', {name});
}

function signed() {
  return screen.getByLabelText<HTMLInputElement>('Signed');
}

function write(element: Element, value: string) {
  fireEvent.change(element, {target: {value}});
}

function press(name: string) {
  fireEvent.click(screen.getByRole('button', {name}));
}

function shown() {
  return [
    textbox('Terms').value,
    signed().value,
    combobox('Office').textContent,
    combobox('City').value,
    screen.getByRole<HTMLInputElement>('checkbox', {name: 'Paid'}).checked,
  ];
}

const asTheTemplate = [terms, '0950-03-01', 'London', 'paris', true];

/** Whether the browser would ask before the page is closed. */
function asksBeforeLeaving() {
  const leaving = new Event('beforeunload', {cancelable: true});
  window.dispatchEvent(leaving);
  return leaving.defaultPrevented;
}

/** What the last request for a document held, once it has arrived. */
async function sent(page: ReturnType<typeof renderApp>) {
  await screen.findByText('Offer.docx downloaded.');
  const [, init] = page.fetch.mock.calls.at(-1) ?? [];
  const body: unknown = JSON.parse(
    typeof init?.body === 'string' ? init.body : 'null',
  );
  return body;
}

test('shows what the template holds, with no blank field', async () => {
  await openForm();

  expect(shown()).toStrictEqual(asTheTemplate);
  expect(screen.getByText('No blank fields')).toBeDefined();
  expect(screen.queryByRole('button', {name: 'Clear answers'})).toBeNull();
});

test('has nothing to lose while the values are untouched', async () => {
  await openForm();

  fireEvent.focus(combobox('City'));
  fireEvent.blur(combobox('City'));

  expect(combobox('City').value).toBe('paris');
  expect(asksBeforeLeaving()).toBe(false);
  fireEvent.click(screen.getByLabelText('Close'));
  await waitFor(() => expect(window.location.hash).toBe('#/'));
  expect(screen.queryByText('Close without saving?')).toBeNull();
});

test('sends untouched values back, without any question', async () => {
  const page = await openForm();

  press('Download Word file');

  await expect(sent(page)).resolves.toStrictEqual({answers: starts});
});

test('asks about a changed value until it is back', async () => {
  await openForm();

  write(textbox('Terms'), 'Sixty days.');
  expect(asksBeforeLeaving()).toBe(true);

  write(textbox('Terms'), terms);
  expect(asksBeforeLeaving()).toBe(false);
});

test('counts an emptied value as blank, and sends it empty', async () => {
  const page = await openForm();

  write(textbox('Terms'), '');

  expect(screen.getByText('1 blank field')).toBeDefined();
  expect(asksBeforeLeaving()).toBe(true);
  press('Download Word file');
  const asked = await screen.findByRole('dialog', {
    name: 'Download with 1 blank field?',
  });
  fireEvent.click(within(asked).getByRole('button', {name: 'Download'}));
  await expect(sent(page)).resolves.toStrictEqual({
    answers: {...starts, 'name:Terms': ''},
  });
});

test('brings the template’s values back on Clear answers', async () => {
  await openForm();
  write(textbox('Terms'), '');
  write(signed(), '2026-09-15');
  write(combobox('City'), 'York');

  press('Clear answers');
  const asked = await screen.findByRole('dialog', {name: 'Clear all answers?'});
  expect(asked.textContent).toContain(
    "Fields go back to how the template has them. You can't undo this.",
  );
  fireEvent.click(within(asked).getByRole('button', {name: 'Clear'}));

  await waitFor(() => expect(shown()).toStrictEqual(asTheTemplate));
  expect(asksBeforeLeaving()).toBe(false);
});

test('says that boxes of one name are ticked in some places', async () => {
  await openForm({...checkbox('Insured'), occurrences: 2, differs: true});

  expect(
    screen.getByRole('checkbox', {
      name: 'Insured',
      description: 'Used in 2 places. Ticked in some places in the template',
    }),
  ).toBeDefined();
});
