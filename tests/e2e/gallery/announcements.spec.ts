import {expect} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {chooseFile, wordUpload} from '../helpers/files';
import {holdRequests} from '../helpers/hold-requests';
import {test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';

// The file without fields is refused.
test.use(causesErrors(errorStatus(422)));

test('announces loading, uploads, refusals, deletion and counts', async ({
  page,
}) => {
  const said = await recordAnnouncements(page);
  // The list can arrive before the gallery's code, skipping the loading state.
  const release = await holdRequests(page, '/api/templates');
  await page.goto('/');
  await expect(page.getByText('Loading templates…')).toBeVisible();
  await expect.poll(() => said).toContain('Loading templates…');

  release();
  await expect(page.getByText('Add your first template')).toBeVisible();
  await chooseFile(page, wordUpload('Empty.docx', 'No fields.'));
  await expect
    .poll(() => said.join('\n'))
    .toContain("Couldn't upload Empty.docx.");
  await chooseFile(page, wordUpload('Notes.docx'));
  await expect.poll(() => said.join('\n')).toContain('Notes uploaded.');
  expect(said).toContain(
    'Uploading Notes.docx. Checking the document for fields…',
  );
  await expect(page.getByRole('status')).toHaveText('1 template');

  await page.getByRole('button', {name: 'Delete Notes'}).click();
  await expect
    .poll(() => said.join('\n'))
    .toContain('"Notes" is in the recycle bin.');
});
