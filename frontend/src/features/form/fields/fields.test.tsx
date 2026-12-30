// @vitest-environment jsdom

import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  checkbox,
  choice,
  date,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '../form.test-helper';

const address = `/templates/${templateId}`;
const cities = ['Leeds', 'London', 'Paris'];

afterEach(resetApp);

async function openForm(...fields: Parameters<typeof library>[0]) {
  renderApp(library(fields), address);
  await screen.findByRole('heading', {level: 1, name: 'Offer'});
}

function textbox(name: string) {
  return screen.getByRole<HTMLTextAreaElement>('textbox', {name});
}

function combobox(name: string) {
  return screen.getByRole<HTMLInputElement>('combobox', {name});
}

function write(element: Element, value: string) {
  fireEvent.change(element, {target: {value}});
}

function press(element: Element, key: string) {
  fireEvent.keyDown(element, {key});
}

test('shows every field once, in order, with its control', async () => {
  await openForm(
    text('Client', 3),
    date('Start'),
    choice('Office', false, ...cities),
    choice('City', true, ...cities),
    checkbox('Remote'),
  );

  expect(textbox('Client').tagName).toBe('TEXTAREA');
  expect(screen.getByLabelText('Start').getAttribute('type')).toBe('date');
  expect(combobox('Office').tagName).toBe('BUTTON');
  expect(combobox('Office').textContent).toBe('Choose an option');
  expect(combobox('City').placeholder).toBe('Choose or type');
  const remote = screen.getByRole<HTMLInputElement>('checkbox', {
    name: 'Remote',
  });
  expect(remote.checked).toBe(false);
  expect(screen.getAllByText('Used in 3 places')).toHaveLength(1);
  expect(textbox('Client').getAttribute('aria-describedby')).not.toBeNull();
  expect(textbox('Client').required).toBe(false);
  expect(screen.queryByText('*')).toBeNull();
});

test('keeps fields with the same label apart', async () => {
  await openForm(
    {...text('Name'), id: 'first'},
    {...text('Name'), id: 'second'},
  );
  const [first, second] = screen.getAllByRole<HTMLTextAreaElement>('textbox', {
    name: 'Name',
  });

  write(first ?? document.body, 'Ada');

  expect(first?.value).toBe('Ada');
  expect(second?.value).toBe('');
});

test('takes 10,000 characters, and says at once that more is too long', async () => {
  await openForm(text('Notes'));
  const notes = textbox('Notes');
  const error = 'Use 10,000 characters or fewer';
  // Each of these is one character, though JavaScript counts two.
  write(notes, '𝒜'.repeat(10_000));
  expect(screen.queryByText(error)).toBeNull();

  write(notes, 'a'.repeat(10_001));

  expect((await screen.findByRole('alert')).textContent).toContain(error);
  expect(notes.getAttribute('aria-invalid')).toBe('true');
  expect(notes.value).toHaveLength(10_001);
  write(notes, 'a');
  await waitFor(() => expect(screen.queryByText(error)).toBeNull());
});

test('shows an unfinished date on leaving, until it is fixed', async () => {
  await openForm(date('Start'));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  const error = 'Enter a real date, or clear it';
  let isBad = true;
  Object.defineProperty(start, 'validity', {
    get: () => ({badInput: isBad}),
  });

  expect(screen.queryByText(error)).toBeNull();
  fireEvent.blur(start);
  expect((await screen.findByRole('alert')).textContent).toContain(error);

  isBad = false;
  write(start, '2026-12-24');

  expect(screen.queryByText(error)).toBeNull();
});

test('keeps a date message away while the date is corrected', async () => {
  await openForm(date('Start'));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  const error = 'Enter a real date, or clear it';
  let isBad = true;
  Object.defineProperty(start, 'validity', {
    get: () => ({badInput: isBad}),
  });
  fireEvent.blur(start);

  // The first digit of a day makes a date, and the next one none.
  isBad = false;
  write(start, '2027-02-03');
  expect(screen.queryByText(error)).toBeNull();
  isBad = true;
  write(start, '');
  expect(screen.queryByText(error)).toBeNull();

  fireEvent.blur(start);
  expect((await screen.findByRole('alert')).textContent).toContain(error);
});

test('asks for a four-digit year once the date field is left', async () => {
  await openForm(date('Start'), text('Note'));
  const start = screen.getByLabelText<HTMLInputElement>('Start');
  const error = 'Enter the year with four digits';

  // Typing a year passes through smaller ones, which are not yet wrong.
  write(start, '0026-01-05');
  expect(screen.queryByText(error)).toBeNull();
  fireEvent.blur(start);
  expect((await screen.findByRole('alert')).textContent).toContain(error);

  write(start, '1898-05-14');
  fireEvent.blur(start);
  await waitFor(() => expect(screen.queryByText(error)).toBeNull());

  write(start, '1000-01-01');
  fireEvent.blur(start);
  await waitFor(() => expect(screen.queryByText(error)).toBeNull());

  write(start, '0999-12-31');
  fireEvent.blur(start);
  expect((await screen.findByRole('alert')).textContent).toContain(error);

  write(start, '');
  write(textbox('Note'), '0026-01-05');
  fireEvent.blur(textbox('Note'));
  await waitFor(() => expect(screen.queryByText(error)).toBeNull());
});

test('offers no year of more than four digits', async () => {
  await openForm(date('Start'));

  expect(screen.getByLabelText('Start').getAttribute('max')).toBe('9999-12-31');
});

test('says that other text in a combo box is used as typed', async () => {
  await openForm(
    choice('City', true, ...cities),
    choice('Office', false, ...cities),
  );
  const city = combobox('City');
  const note = 'Not in the list. It will be used as typed';
  expect(screen.queryByText(note)).toBeNull();

  write(city, 'Lon');
  expect(screen.getByText(note)).toBeDefined();

  write(city, 'London');
  expect(screen.queryByText(note)).toBeNull();

  write(city, ' ');
  expect(screen.queryByText(note)).toBeNull();
});

test('takes an option typed without capitals, in its spelling', async () => {
  await openForm(choice('City', true, ...cities));
  const city = combobox('City');

  write(city, 'london');
  expect(screen.queryByText(/Not in the list/u)).toBeNull();
  fireEvent.blur(city);

  expect(city.value).toBe('London');
});

test('keeps the spelling typed when the list has that one too', async () => {
  await openForm(choice('Code', true, 'IT', 'It'));
  const code = combobox('Code');

  write(code, 'It');
  fireEvent.blur(code);

  expect(code.value).toBe('It');
});

test.each(['Lon', 'Xyz'])(
  'keeps "%s", typed in a combo box, through Tab, Escape and leaving',
  async (typed) => {
    await openForm(choice('City', true, ...cities));
    const city = combobox('City');
    fireEvent.click(city);
    write(city, typed);

    press(city, 'Tab');
    fireEvent.blur(city);
    expect(city.value).toBe(typed);

    fireEvent.focus(city);
    write(city, `${typed}!`);
    write(city, typed);
    press(city, 'Escape');
    fireEvent.mouseDown(document.body);

    expect(city.value).toBe(typed);
  },
);

test('filters a combo box, and shows no empty list', async () => {
  await openForm(choice('City', true, ...cities));
  const city = combobox('City');
  fireEvent.click(city);
  expect(screen.getAllByRole('option')).toHaveLength(3);

  write(city, 'lo');
  expect(screen.getByRole('option').textContent).toBe('London');

  write(city, 'Xyz');
  expect(screen.queryByRole('listbox')).toBeNull();
  press(city, 'Enter');
  expect(city.value).toBe('Xyz');
});

test('takes the highlighted option on Enter, and a clicked one', async () => {
  await openForm(choice('City', true, ...cities));
  const city = combobox('City');
  fireEvent.click(city);
  write(city, 'Lon');

  press(city, 'Enter');
  expect(city.value).toBe('London');

  fireEvent.click(city);
  expect(screen.getAllByRole('option')).toHaveLength(3);
  fireEvent.click(screen.getByRole('option', {name: 'Paris'}));
  expect(city.value).toBe('Paris');

  write(city, '');
  expect(city.value).toBe('');
});

test('chooses from a dropdown, and clears it', async () => {
  await openForm(choice('Office', false, ...cities));
  const office = combobox('Office');
  fireEvent.click(office);

  fireEvent.click(screen.getByRole('option', {name: 'Paris'}));
  expect(office.textContent).toBe('Paris');

  fireEvent.click(screen.getByRole('button', {name: 'Clear Office'}));
  expect(office.textContent).toBe('Choose an option');
});
