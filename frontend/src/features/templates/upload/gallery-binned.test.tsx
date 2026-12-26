// @vitest-environment jsdom

import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  binnedAnswer,
  listOf,
  refusal,
  summary,
  templateAnswer,
} from '../api-answers.test-helper';
import {
  chooseFiles,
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
  expect(screen.getByRole('group').textContent).toContain(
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
