// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {hashOf, listOf, summary} from '@/lib/api-answers.test-helper';
import {chooseTable, renderGallery, resetPage} from '../gallery.test-helper';

afterEach(resetPage);

const hash = hashOf('Invoice');

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', {name});
}

/** Opens the dialog, with a clipboard that answers as told. */
async function openDialog(writeText?: (text: string) => Promise<void>) {
  const gallery = renderGallery(() => listOf(summary('Invoice')));
  vi.stubGlobal('navigator', {clipboard: writeText && {writeText}});
  await screen.findByRole('link', {name: 'Invoice'});
  chooseTable();
  fireEvent.click(
    await screen.findByRole('button', {
      name: `Fingerprint ${hash.slice(0, 8)} of Invoice`,
    }),
  );
  const dialog = await screen.findByRole('dialog', {
    name: 'Fingerprint of "Invoice"',
  });
  return {...gallery, dialog, copy: button('Copy fingerprint')};
}

test('shows the whole hash in groups of eight', async () => {
  const {dialog} = await openDialog();

  expect(dialog.textContent).toContain('SHA-256 hash of the uploaded file');
  for (const group of hash.match(/.{8}/gu) ?? []) {
    expect(within(dialog).getAllByText(group).length).toBeGreaterThan(0);
  }
  // Nothing parts the groups in the text, so a selection has no spaces.
  expect(dialog.textContent).toContain(hash);
  expect(dialog.textContent).toContain(
    'Files with the same 64 characters are exactly the same. Saving a file again in Word can change its fingerprint, even if the text is the same.',
  );
});

test('copies the hash without spaces, and says so', async () => {
  const writeText = vi.fn<(text: string) => Promise<void>>(() =>
    Promise.resolve(),
  );
  const {copy} = await openDialog(writeText);

  fireEvent.click(copy);

  await screen.findByText('Fingerprint copied.');
  expect(writeText.mock.calls).toStrictEqual([[hash]]);
});

test.each([
  {browser: 'refuses', writeText: () => Promise.reject(new Error('No.'))},
  {browser: 'has no clipboard', writeText: undefined},
])('says so when the browser $browser', async ({writeText}) => {
  const {copy, dialog} = await openDialog(writeText);

  fireEvent.click(copy);

  await screen.findByText(
    "The browser didn't copy it. Select the characters and copy them yourself.",
  );
  expect(dialog.textContent).toContain(hash);
});

test('closes on Close and asks for nothing more', async () => {
  const {requests} = await openDialog();

  fireEvent.click(button('Close'));

  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  expect(await requests()).toHaveLength(1);
});

test('shows one full fingerprint on demand without opening a dialog or PDF', async () => {
  const {requests} = renderGallery(() =>
    listOf(summary('Invoice'), summary('Letter')),
  );
  const invoice = await screen.findByRole('button', {
    name: /Fingerprint .* of Invoice/u,
  });
  expect(invoice.textContent).toBe('');
  fireEvent.click(invoice);
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByRole('code').textContent).toBe(hash);
  const letter = button(
    `Fingerprint ${hashOf('Letter').slice(0, 8)} of Letter`,
  );
  fireEvent.focus(letter);
  expect(screen.getByRole('code').textContent).toBe(hashOf('Letter'));
  expect(await requests()).toHaveLength(1);
});

test('hover on a second card keeps the keyboard panel and focus intact', async () => {
  renderGallery(() => listOf(summary('Invoice'), summary('Letter')));
  const invoice = await screen.findByRole('button', {
    name: /Fingerprint .* of Invoice/u,
  });
  fireEvent.focus(invoice);
  const copy = button('Copy fingerprint');
  fireEvent.focus(copy);
  const letter = button(
    `Fingerprint ${hashOf('Letter').slice(0, 8)} of Letter`,
  );
  fireEvent.pointerOver(letter, {pointerType: 'mouse'});
  expect(screen.getByRole('code').textContent).toBe(hash);
  expect(copy.isConnected).toBe(true);
});
