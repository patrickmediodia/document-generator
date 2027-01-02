// @vitest-environment jsdom

import {fireEvent, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  binnedAnswer,
  idOf,
  listOf,
  refusal,
  restoredAnswer,
  summary,
  templateAnswer,
  summaryIn,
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

const other = summary('Other');
const invoice = summary('Invoice', 3);
const deletedAt = '2026-12-24T12:00:00Z';

function cardNames() {
  return screen
    .getAllByRole('heading', {level: 2})
    .map((heading) => heading.textContent);
}

test('says that the uploaded file is in the recycle bin', async () => {
  renderGallery((request) =>
    request.startsWith('POST')
      ? binnedAnswer(invoice, deletedAt)
      : listOf(other),
  );
  await screen.findByRole('heading', {level: 2, name: 'Other'});

  chooseFiles(wordFile('Invoice copy.docx'));

  await screen.findByText('This template is in the recycle bin.');
  const date = new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'}).format(
    new Date(deletedAt),
  );
  expect(galleryMessage().textContent).toContain(
    `It is called "Invoice" and was deleted on ${date}. Your file "Invoice copy.docx" is exactly the same, so nothing was added.`,
  );
  // A deleted template gets no card.
  expect(cardNames()).toStrictEqual(['Other']);
  expect(screen.queryByRole('button', {name: 'Show template'})).toBeNull();
});

test('says so if the shown template has just been moved there', async () => {
  renderGallery((request) => {
    if (request.startsWith('POST')) {
      return templateAnswer(200, invoice);
    }
    return request === 'GET /api/templates'
      ? listOf(invoice, other)
      : refusal(404, 'Binned.', 'template_in_recycle_bin');
  });
  await screen.findByRole('heading', {level: 2, name: 'Other'});
  chooseFiles(wordFile('Invoice copy.docx'));
  await screen.findByText('This template is already here.');

  fireEvent.click(screen.getByRole('button', {name: 'Show template'}));

  await screen.findByText('"Invoice" has just been moved to the recycle bin.');
  await waitFor(() => expect(cardNames()).toStrictEqual(['Other']));
  expect(screen.queryByRole('button', {name: 'Upload again'})).toBeNull();
});

/** Uploads a file whose template is in the bin, beside this gallery. */
async function uploadBinned(
  sameName: ReturnType<typeof summary> | null,
  restored = invoice,
) {
  let list = sameName ? [sameName, other] : [other];
  renderGallery(async (request) => {
    if (request.startsWith('POST /api/templates?')) {
      return binnedAnswer(invoice, deletedAt, sameName);
    }
    if (request.startsWith('POST')) {
      const answer = restoredAnswer(restored);
      list = [await summaryIn(answer), ...list];
      return answer;
    }
    return request === 'GET /api/templates'
      ? listOf(...list)
      : templateAnswer(200, sameName ?? invoice);
  });
  await screen.findByRole('heading', {level: 2, name: 'Other'});
  chooseFiles(wordFile('Invoice copy.docx'));
  await screen.findByRole('button', {name: /^Restore/u});
}

test('offers to restore the uploaded file', async () => {
  await uploadBinned(null);

  fireEvent.click(screen.getByRole('button', {name: 'Restore'}));

  await screen.findByText('"Invoice" is back.');
  expect(cardNames()).toStrictEqual(['Invoice', 'Other']);
});

test('offers the template that has the name now first', async () => {
  const current = {...summary('Invoice'), id: idOf('the newer one')};
  const renamed = {...summary('Invoice (2)'), id: invoice.id};
  await uploadBinned(current, renamed);

  const message = galleryMessage();
  expect(message.textContent).toContain('This file is in the recycle bin.');
  expect(message.textContent).toContain(
    'Another template is called "Invoice" now, and may have replaced it.',
  );
  const buttons = within(message)
    .getAllByRole('button')
    .map((button) => button.textContent)
    // Without "Dismiss", which is an icon.
    .filter((text) => text !== '');
  expect(buttons).toStrictEqual(['Show current', 'Restore old']);

  fireEvent.click(screen.getByRole('button', {name: 'Restore old'}));

  await screen.findByText('Your template is back as "Invoice (2)".');
});

test('moves to the card of the template that has the name now', async () => {
  const current = {...summary('Invoice'), id: idOf('the newer one')};
  await uploadBinned(current);

  fireEvent.click(screen.getByRole('button', {name: 'Show current'}));

  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Invoice'})),
    ).toBe(true),
  );
});

test('moves to that card after a search hid the card marked before it', async () => {
  const current = {...summary('Invoice'), id: idOf('the newer one')};
  let uploads = 0;
  renderGallery((request) => {
    if (request.startsWith('POST')) {
      uploads += 1;
      return uploads === 1
        ? templateAnswer(200, other)
        : binnedAnswer(invoice, deletedAt, current);
    }
    return request === 'GET /api/templates'
      ? listOf(current, other)
      : templateAnswer(200, current);
  });
  await screen.findByRole('heading', {level: 2, name: 'Other'});
  chooseFiles(wordFile('Other copy.docx'));
  await screen.findByText('This template is already here.');
  fireEvent.change(screen.getByRole('searchbox'), {
    target: {value: 'Invoice'},
  });
  chooseFiles(wordFile('Invoice copy.docx'));

  fireEvent.click(await screen.findByRole('button', {name: 'Show current'}));

  await waitFor(() =>
    expect(
      hasFocus(screen.getByRole('heading', {level: 2, name: 'Invoice'})),
    ).toBe(true),
  );
});

test('points to the recycle bin when the library is full', async () => {
  const full =
    'The library is full. Open the recycle bin and delete templates for good, then try again.';
  renderGallery((request) =>
    request.startsWith('POST')
      ? refusal(503, full, 'library_full')
      : listOf(other),
  );
  await screen.findByRole('heading', {level: 2, name: 'Other'});

  chooseFiles(wordFile('Invoice.docx'));

  await screen.findByText(full);
  fireEvent.click(screen.getByRole('button', {name: 'More'}));
  expect(
    screen.getByRole('menuitem', {name: 'Recycle bin'}).getAttribute('href'),
  ).toBe('/recycle-bin');
});
