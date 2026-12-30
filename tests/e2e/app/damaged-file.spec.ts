/* The message for a template whose stored file is damaged. */
import {writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

import {expect} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';
import {openPendingPreview} from '../helpers/hold-requests';

/** The library of the app that the tests start. */
const files = join(tmpdir(), 'docgen-browser-tests', 'files');

test.use(causesErrors(errorStatus(500)));

test('says how to repair a damaged file', async ({page, request}) => {
  await addTemplates(request, 'Invoice');
  const list: unknown = await (await request.get('/api/templates')).json();
  const sha256 =
    /"sha256":"(?<sha256>[^"]+)"/u.exec(JSON.stringify(list))?.groups?.sha256 ??
    '';
  // Changed and not removed: an app refuses to start on a library without files.
  await writeFile(join(files, sha256.slice(0, 2), sha256), 'other bytes');

  await page.goto('/');
  await openPendingPreview(page, () =>
    page.getByRole('link', {name: 'Invoice'}).click(),
  );
  await page.getByRole('button', {name: 'Use this template'}).click();
  await page.getByRole('button', {name: 'Download Word file'}).click();
  // Both fields are blank, which the form asks about first.
  await page.getByRole('button', {name: 'Download', exact: true}).click();

  await expect(page.getByRole('dialog')).toContainText(
    "Couldn't make the document. The file of this template is missing or " +
      'damaged. Upload the same file again to repair it, or ask the person ' +
      'who runs the app to restore it.',
  );
});
