// @vitest-environment jsdom

import {fireEvent, screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {listOf, noAnswer, refusal, summary} from '../api-answers.test-helper';
import {
  chooseFiles,
  renderGallery,
  resetPage,
  wordFile,
} from '../gallery.test-helper';

afterEach(resetPage);

const overlayText = 'Drop a Word file to upload it';

function transfer(...files: File[]) {
  // A browser offers "copy" for a dragged file unless the page says otherwise.
  return {dataTransfer: {types: ['Files'], files, dropEffect: 'copy'}};
}

async function openLibrary() {
  const gallery = renderGallery((request, init) =>
    request.startsWith('GET') ? listOf(summary('Invoice')) : noAnswer(init),
  );
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  return gallery;
}

/** Drags a file over the page and drops it, and says what the page did. */
function dragAndDrop() {
  const over = transfer();
  const overPrevented = !fireEvent.dragOver(window, over);
  const {dropEffect} = over.dataTransfer;
  const overlay = screen.queryByText(overlayText) !== null;
  const dropPrevented = !fireEvent.drop(
    window,
    transfer(wordFile('Lease.docx')),
  );
  return {overPrevented, dropPrevented, overlay, dropEffect};
}

test('uploads a file dropped on the page', async () => {
  await openLibrary();

  expect(dragAndDrop()).toStrictEqual({
    overPrevented: true,
    dropPrevented: true,
    overlay: true,
    dropEffect: 'copy',
  });
  expect(screen.getByText('Uploading Lease.docx')).toBeDefined();
  expect(screen.queryByText(overlayText)).toBeNull();
});

test.each(['dragLeave', 'dragEnd'] as const)(
  'removes the overlay on %s',
  async (end) => {
    await openLibrary();
    fireEvent.dragOver(window, transfer());
    expect(screen.getByText(overlayText)).toBeDefined();

    fireEvent[end](window, transfer());

    expect(screen.queryByText(overlayText)).toBeNull();
  },
);

test('leaves dragged text alone', async () => {
  await openLibrary();

  const prevented = !fireEvent.dragOver(window, {
    dataTransfer: {types: ['text/plain'], files: []},
  });

  expect(prevented).toBe(false);
  expect(screen.queryByText(overlayText)).toBeNull();
});

const ignored = {
  overPrevented: true,
  dropPrevented: true,
  overlay: false,
  // The pointer shows that a drop is not allowed.
  dropEffect: 'none',
};

test('ignores a drop while the list loads', () => {
  const {fetch} = renderGallery(async (_request, init) => noAnswer(init));

  expect(dragAndDrop()).toStrictEqual(ignored);
  expect(fetch).toHaveBeenCalledTimes(1);
});

test('ignores a drop when the list failed', async () => {
  const {fetch} = renderGallery(() => refusal(503, 'No store.'));
  await screen.findByText('No store.');

  expect(dragAndDrop()).toStrictEqual(ignored);
  expect(fetch).toHaveBeenCalledTimes(1);
});

test('ignores a drop during an upload', async () => {
  const {fetch} = await openLibrary();
  chooseFiles(wordFile('First.docx'));

  expect(dragAndDrop()).toStrictEqual(ignored);
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('ignores a drop while a dialog is open', async () => {
  const {fetch} = await openLibrary();
  fireEvent.click(
    screen.getByRole('button', {name: /^Fingerprint .* of Invoice$/u}),
  );

  expect(dragAndDrop()).toStrictEqual(ignored);
  expect(fetch).toHaveBeenCalledTimes(1);
});
