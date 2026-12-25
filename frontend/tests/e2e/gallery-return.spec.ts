/*
 * The gallery that comes back after a form: a running upload goes on, and the
 * list is up to date.
 */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {chooseFile, wordUpload} from './files';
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
  await page.getByRole('link', {name: 'Templates'}).click();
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

test('leaves the list alone while a form hides it, and returns to the card', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Invoice');
  await page.goto('/');
  await openForm(page, 'Invoice');
  await page.getByRole('textbox', {name: 'Client'}).focus();
  let lists = 0;
  page.on('request', (sent) => {
    lists += sent.url().endsWith('/api/templates') ? 1 : 0;
  });

  // As on the way back from another tab.
  await page.evaluate(() => {
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await backToGallery(page);

  await expect(page.getByRole('link', {name: 'Invoice'})).toBeFocused();
  expect(lists).toBe(1);
});
