import {expect} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {chooseFile, wordUpload} from '../helpers/files';
import {holdRequests} from '../helpers/hold-requests';
import {addTemplates, test} from '../helpers/library';
import {libraryMessage} from '../helpers/library-message';
import {causesErrors, errorStatus} from '../helpers/page-errors';

test.describe(() => {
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
});
for (const width of [320, 1280]) {
  test(`announces Undo and tabs through deletion at ${width}px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 720});
    const normal: string[] = [];
    await recordAnnouncements(page, (message, priority) => {
      if (priority === 'normal') {
        normal.push(message);
      }
    });
    await addTemplates(request, 'Offer');
    await page.goto('/');
    await page.getByRole('button', {name: 'Delete Offer'}).press('Enter');
    await expect
      .poll(() => normal.join(' '))
      .toContain('You can restore it for 30 days.,Undo');
    await expect(libraryMessage(page)).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(
      page.getByRole('button', {name: width === 320 ? 'Dismiss' : 'Undo'}),
    ).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(
      page.getByRole('button', {name: width === 320 ? 'Undo' : 'Dismiss'}),
    ).toBeFocused();
    await page.getByRole('button', {name: 'Dismiss'}).press('Enter');
    await expect(page.getByRole('button', {name: 'Upload'})).toBeFocused();
  });
}
