/*
 * The gallery that comes back after a form: a running upload goes on, and the
 * list is up to date.
 */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {recordAnnouncements} from './announced';
import {chooseFile, draggedFile, wordUpload} from './files';
import {addTemplates, test} from './library';

/** Keeps every upload from reaching the API until it is let go. */
async function holdUploads(page: Page) {
  let letGo: () => void;
  const held = new Promise<void>((resolve) => {
    letGo = resolve;
  });
  await page.route('/api/templates?*', async (route) => {
    await held;
    await route.continue();
  });
  return () => letGo();
}

async function openForm(page: Page, name: string) {
  await page.getByRole('link', {name, exact: true}).click();
  await expect(page.getByRole('heading', {level: 1, name})).toBeFocused();
}

async function backToGallery(page: Page) {
  await page.getByRole('button', {name: 'Close'}).click();
}

test('shows the result of an upload that ran while a form was open', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
  const letGo = await holdUploads(page);
  await chooseFile(page, wordUpload('Offer.docx'));
  await page.getByRole('searchbox').fill('o');

  await openForm(page, 'Invoice');
  await backToGallery(page);
  await expect(page.getByRole('progressbar')).toBeVisible();

  await openForm(page, 'Invoice');
  const stored = page.waitForResponse('/api/templates?*');
  letGo();
  await stored;
  await backToGallery(page);

  await expect(page.getByRole('link', {name: 'Offer'})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Dismiss'})).toBeVisible();
  await expect(page.getByRole('progressbar')).toBeHidden();
});

test('announces the end of an upload while a form is open', async ({
  page,
  request,
}) => {
  const said = await recordAnnouncements(page);
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
  const letGo = await holdUploads(page);
  await chooseFile(page, wordUpload('Offer.docx'));
  await openForm(page, 'Invoice');

  letGo();

  await expect.poll(() => said.join('\n')).toContain('Offer uploaded.');
  await expect(page.getByRole('dialog')).toBeVisible();
});

test('ignores a file dropped on the page while a form is open', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await openForm(page, 'Invoice');
  const uploads: string[] = [];
  page.on('request', (sent) => {
    if (sent.method() === 'POST') {
      uploads.push(sent.url());
    }
  });
  const dataTransfer = await draggedFile(page, 'Notes.docx');
  const overlay = page.getByText('Drop a Word file to upload it');

  const drawer = page.getByRole('dialog');
  await drawer.dispatchEvent('dragover', {dataTransfer});
  await expect(overlay).toBeHidden();
  await drawer.dispatchEvent('drop', {dataTransfer});
  await backToGallery(page);

  await expect(page.getByRole('status')).toHaveText('1 template');
  expect(uploads).toStrictEqual([]);
});

test('drops a card whose template went while a form was open', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Invoice');
  await page.goto('/');
  await openForm(page, 'Invoice');
  const listed = await request.get('/api/templates');
  const id = /"id":"(?<id>[^"]+)","name":"Offer"/u.exec(await listed.text());
  await request.delete(`/api/templates/${id?.groups?.id ?? ''}`);

  await backToGallery(page);

  await expect(page.getByRole('link', {name: 'Invoice'})).toBeFocused();
  await expect(page.getByRole('link', {name: 'Offer'})).toBeHidden();
});
