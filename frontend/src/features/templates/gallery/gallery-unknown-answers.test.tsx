// @vitest-environment jsdom
/* Checks what the gallery says of answers that it does not know or cannot use. */
import {screen} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {
  createdTemplate,
  listOf,
  refusal,
  summary,
} from '@/lib/api-answers.test-helper';
import {
  galleryMessage,
  chooseFiles,
  renderGallery,
  resetPage,
  wordFile,
} from '../gallery.test-helper';

afterEach(resetPage);

const standard = 'Check that the app is running, then try again.';

/** A tab left open during an update knows no code that came later. */
const newCode = 'a_code_from_the_future';

test('shows the message of a refusal with a code that it lacks', async () => {
  renderGallery(() => refusal(503, 'New trouble.', newCode));

  await expect(screen.findByText('New trouble.')).resolves.toBeDefined();
});

test('shows the message of a notice with a code that it lacks', async () => {
  renderGallery((request) =>
    request.startsWith('POST')
      ? createdTemplate('Lease', 2, [{code: newCode, message: 'New notice.'}])
      : listOf(),
  );
  await screen.findByText('Add your first template');

  chooseFiles(wordFile('Lease.docx'));

  await expect(screen.findByText('New notice.')).resolves.toBeDefined();
});

const invoice = summary('Invoice');

const unusable: [string, () => Response][] = [
  [
    'an unreadable upload time',
    () => listOf({...invoice, uploaded_at: '2026-01-01T12:00:00+01'}),
  ],
  ['the wrong shape', () => Response.json({templates: {}})],
  [
    'a count below 0',
    () => Response.json({templates: [{...invoice, field_count: -1}]}),
  ],
  [
    'HTML with status 200',
    () =>
      new Response('<!doctype html><title>Sign in</title>', {
        headers: {'content-type': 'text/html'},
      }),
  ],
  ['no content', () => new Response(null, {status: 204})],
  [
    'an empty success',
    () => new Response('', {headers: {'content-length': '0'}}),
  ],
  ['an error without JSON', () => new Response('Bad gateway', {status: 502})],
];

test.each(unusable)('has its usual message after %s', async (_name, answer) => {
  renderGallery(answer);

  await expect(screen.findByText(standard)).resolves.toBeDefined();
  expect(screen.getByText("Couldn't load your templates")).toBeDefined();
});

test.each([
  ['HTML', () => new Response('<p>Done</p>', {status: 201})],
  ['no content', () => new Response(null, {status: 204})],
  ['an error without JSON', () => new Response('Bad gateway', {status: 502})],
])('cannot confirm an upload that gets %s', async (_name, answer) => {
  renderGallery((request) =>
    request.startsWith('POST') ? answer() : listOf(),
  );
  await screen.findByText('Add your first template');

  chooseFiles(wordFile('Lease.docx'));

  await expect(
    screen.findByRole('button', {name: 'Dismiss'}),
  ).resolves.toBeDefined();
  expect(galleryMessage().textContent).toContain(
    'The template may have been saved.',
  );
});
