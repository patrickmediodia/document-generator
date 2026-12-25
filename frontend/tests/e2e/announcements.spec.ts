import {expect} from '@playwright/test';

import {recordAnnouncements} from './announced';
import {chooseFile, wordUpload} from './files';
import {test} from './library';
import {causesErrors, errorStatus} from './page-errors';

// The file without fields is refused.
test.use(causesErrors(errorStatus(422)));

test('announces loading, uploads, refusals, deletion and counts', async ({
  page,
}) => {
  const said = await recordAnnouncements(page);
  await page.goto('/');
  await expect.poll(() => said).toContain('Loading templates…');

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
  await page.getByRole('button', {name: 'Delete', exact: true}).click();
  await expect.poll(() => said.join('\n')).toContain('Notes deleted.');
});
