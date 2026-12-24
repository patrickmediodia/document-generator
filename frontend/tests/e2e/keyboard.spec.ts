import {expect} from '@playwright/test';
import type {APIRequestContext, Locator, Page} from '@playwright/test';

import {addTemplates, draggedFile, test, wordUpload} from './library';

/** Tabs to the next control, which must be this one and must look focused. */
async function expectNextStop(page: Page, control: Locator) {
  const before = await control.screenshot({animations: 'disabled'});
  await page.keyboard.press('Tab');
  await expect(control).toBeFocused();
  const after = await control.screenshot({animations: 'disabled'});
  expect(after.equals(before)).toBe(false);
}

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

async function openTwo(page: Page, request: APIRequestContext) {
  await addTemplates(request, 'Offer', 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Offer'})).toBeVisible();
}

test('reaches every control in the order it appears', async ({
  page,
  request,
}) => {
  await openTwo(page, request);
  const search = page.getByRole('searchbox');

  await expectNextStop(page, button(page, 'Upload'));
  await expectNextStop(page, search);
  await expectNextStop(page, button(page, 'Delete Invoice'));
  await expectNextStop(page, button(page, 'Delete Offer'));

  await search.focus();
  await page.keyboard.type('inv');
  await expectNextStop(page, button(page, 'Clear search'));
  await page.keyboard.press('Enter');
  await expect(search).toBeFocused();
  await expect(search).toHaveValue('');
});

test('keeps focus around the delete dialog', async ({page, request}) => {
  await openTwo(page, request);
  const opener = button(page, 'Delete Offer');

  await opener.press('Enter');
  await expect(button(page, 'Cancel')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(opener).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(button(page, 'Cancel')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(opener).toBeFocused();

  await page.keyboard.press('Enter');
  await expectNextStop(page, button(page, 'Delete'));
  await page.keyboard.press('Enter');
  await expect(page.getByText('Offer deleted.')).toBeVisible();
  await expect(page.getByRole('heading', {level: 1})).toBeFocused();
});

test('clears a search without matches and dismisses a message', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await page.getByRole('searchbox').fill('zz');
  await page.getByText('Clear search').press('Enter');
  await expect(page.getByRole('searchbox')).toBeFocused();

  const chooser = page.waitForEvent('filechooser');
  await button(page, 'Upload').press('Enter');
  await (
    await chooser
  ).setFiles(wordUpload('Notes.docx', '{{a}}', '{{b', '{{c', '{{d', '{{e'));
  await button(page, 'Show all 4 items').press('Enter');
  await expect(page.getByRole('group')).toBeFocused();
  await button(page, 'Dismiss').press('Enter');
  await expect(button(page, 'Upload')).toBeFocused();
});

test('keeps focus through failed uploads', async ({page}) => {
  await page.route('/api/templates?*', (route) =>
    route.fulfill({status: 503, json: {code: 'server_busy', message: 'Busy.'}}),
  );
  await page.goto('/');
  const chooser = page.waitForEvent('filechooser');
  await button(page, 'Upload').press('Enter');
  await (await chooser).setFiles(wordUpload('Notes.docx'));

  await button(page, 'Try again').press('Enter');
  await expect(page.getByRole('heading', {level: 1})).toBeFocused();

  await page.unroute('/api/templates?*');
  await page.route('/api/templates?*', (route) => route.abort());
  await button(page, 'Try again').press('Enter');
  await button(page, 'Refresh list').press('Enter');
  await expect(page.getByRole('heading', {level: 1})).toBeFocused();

  await page.getByLabel('Word file').setInputFiles({
    ...wordUpload('old.docx'),
    name: 'old.doc',
  });
  await button(page, 'Dismiss').focus();
  const second = page.waitForEvent('filechooser');
  await button(page, 'Choose another file').press('Enter');
  await page.unroute('/api/templates?*');
  await (await second).setFiles(wordUpload('Notes.docx'));
  await expect(page.getByText('Notes uploaded.')).toBeVisible();
  await expect(button(page, 'Upload')).toBeFocused();
});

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

  await button(page, 'Delete Invoice').click();
  await page.locator('body').dispatchEvent('dragover', {dataTransfer});
  await page.locator('body').dispatchEvent('drop', {dataTransfer});
  await expect(overlay).toBeHidden();
  await button(page, 'Cancel').click();
  await expect(page.getByRole('heading', {level: 2})).toHaveText(['Invoice']);
});
