/* Accepts drops only when the library is available. */
import {expect} from '@playwright/test';

import {chooseView} from '../helpers/toolbar';
import {draggedFile} from '../helpers/files';
import {addTemplates, test} from '../helpers/library';

test('shows the drop overlay only while a drop is wanted', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
  const dataTransfer = await draggedFile(page, 'Notes.docx');
  const overlay = page.getByText('Drop a Word file to upload it');

  await page.locator('body').dispatchEvent('dragover', {dataTransfer});
  await expect(overlay).toBeVisible();
  await page.locator('body').dispatchEvent('dragleave', {dataTransfer});
  await expect(overlay).toBeHidden();

  await chooseView(page, 'Table');
  await page.getByRole('button', {name: /^Fingerprint /u}).click();
  await page.locator('body').dispatchEvent('dragover', {dataTransfer});
  await page.locator('body').dispatchEvent('drop', {dataTransfer});
  await expect(overlay).toBeHidden();
  await page.getByRole('button', {name: 'Close'}).click();
  await expect(page.getByRole('table').getByRole('link')).toHaveText([
    'Invoice',
  ]);
});
