/*
 * The gallery that comes back after a form: a running upload goes on, and the
 * list is up to date.
 */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {openRecycleBin} from '../helpers/toolbar';
import {recordAnnouncements} from '../helpers/announced';
import {chooseFile, draggedFile, wordUpload} from '../helpers/files';
import {holdRequests, openPendingPreview} from '../helpers/hold-requests';
import {addTemplates, storedUpload, test} from '../helpers/library';
import {libraryMessage} from '../helpers/library-message';
import {causesErrors, errorStatus} from '../helpers/page-errors';

async function openForm(page: Page, name: string) {
  await openPendingPreview(page, () =>
    page.getByRole('link', {name, exact: true}).click(),
  );
  await page.getByRole('button', {name: 'Use this template'}).click();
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
  const letGo = await holdRequests(page, '/api/templates?*');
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
  const letGo = await holdRequests(page, '/api/templates?*');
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

test('asks for nothing while a form is open, and returns to the card', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await openForm(page, 'Invoice');
  let asked = 0;
  page.on('request', (sent) => {
    if (new URL(sent.url()).pathname === '/api/templates') {
      asked += 1;
    }
  });

  // The tab is hidden, then shown again.
  await page.evaluate(() => {
    for (const state of ['hidden', 'visible']) {
      Object.defineProperty(document, 'visibilityState', {
        configurable: true,
        get: () => state,
      });
      document.dispatchEvent(new Event('visibilitychange'));
    }
  });
  await expect(page.getByRole('heading', {level: 1})).toBeFocused();
  expect(asked).toBe(0);
  await backToGallery(page);

  await expect(page.getByRole('link', {name: 'Invoice'})).toBeFocused();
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

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('returns to the card, not to a message of a deletion', async ({
    page,
  }) => {
    await addTemplates(page.request, 'Offer', 'Invoice');
    await page.goto('/');
    await chooseFile(page, storedUpload('Offer', 'Offer copy.docx'));
    const show = page.getByRole('button', {name: 'Show template'});
    await expect(show).toBeVisible();
    let answer: () => void = () => undefined;
    const held = new Promise<void>((resolve) => {
      answer = resolve;
    });
    let isCheck = true;
    await page.route('/api/templates/*', async (route) => {
      if (!isCheck) {
        await route.continue();
        return;
      }
      isCheck = false;
      await held;
      await route.fulfill({
        status: 404,
        json: {code: 'template_not_found', message: 'Gone.'},
      });
    });
    await show.click();
    await openForm(page, 'Invoice');
    const checked = page.waitForResponse((found) => found.status() === 404);
    answer();
    await checked;

    await backToGallery(page);

    await expect(page.getByRole('link', {name: 'Invoice'})).toBeFocused();
    await expect(page.getByText('was deleted for good')).toBeVisible();
  });
});

async function openBinDuringUpload(page: Page) {
  const said = await recordAnnouncements(page);
  await addTemplates(page.request, 'Invoice');
  await page.goto('/');
  const release = await holdRequests(page, '/api/templates?*');
  await chooseFile(page, wordUpload('Offer.docx'));
  await page.getByRole('searchbox').fill('Inv');
  await openRecycleBin(page);
  await expect(
    page.getByRole('heading', {name: 'The recycle bin is empty.'}),
  ).toBeVisible();
  await expect(page.getByLabel('Search templates')).toHaveCount(0);

  return {release, said};
}

test('keeps an upload that finishes in the bin', async ({page}) => {
  const {release, said} = await openBinDuringUpload(page);
  const refreshed = page.waitForResponse('/api/recycle-bin');
  release();
  await refreshed;
  expect(said.join('\n')).not.toContain('Offer uploaded.');
  await page.goBack();
  await expect(
    page.getByRole('button', {name: 'More', exact: true}),
  ).toBeFocused();
  await expect(page.getByRole('link', {name: 'Offer'})).toBeVisible();
  await expect.poll(() => said.join('\n')).toContain('Offer uploaded.');
});

test('keeps an upload that finishes after returning', async ({page}) => {
  const {release, said} = await openBinDuringUpload(page);
  await page.goBack();
  await expect(
    page.getByRole('button', {name: 'More', exact: true}),
  ).toBeFocused();
  await expect(page.getByRole('searchbox')).toHaveValue('Inv');
  await expect(page.getByText('Uploading Offer.docx')).toBeVisible();
  release();
  await expect(page.getByRole('link', {name: 'Offer'})).toBeVisible();
  await expect.poll(() => said.join('\n')).toContain('Offer uploaded.');
});

test('returns to the same search, scroll position and card before the list arrives', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 375, height: 650});
  await addTemplates(
    request,
    ...Array.from({length: 10}, (_, i) => `Offer ${i}`),
  );
  await page.goto('/');
  await page.getByRole('searchbox').fill('Off');
  const last = page.getByRole('link', {name: 'Offer 0'});
  await last.scrollIntoViewIfNeeded();
  const top = await page.evaluate(() => window.scrollY);
  expect(top).toBeGreaterThan(0);
  await openForm(page, 'Offer 0');
  const release = await holdRequests(page, '/api/templates');
  const list = page.waitForRequest('/api/templates');
  await backToGallery(page);
  await list;
  await expect(last).toBeVisible();
  await expect(page.getByRole('searchbox')).toHaveValue('Off');
  release();
  await expect(last).toBeFocused();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(top);
});

test('announces an earlier upload again on return from the bin', async ({
  page,
}) => {
  const said = await recordAnnouncements(page);
  await page.goto('/');
  await chooseFile(page, wordUpload('Offer.docx'));
  await expect.poll(() => said.join(' ')).toContain('Offer uploaded.');
  await openRecycleBin(page);
  await expect(page.getByText('The recycle bin is empty.')).toBeVisible();
  said.length = 0;
  await page.goBack();
  await expect.poll(() => said.join(' ')).toContain('Offer uploaded.');
});

async function openBinDuringDelete(page: Page) {
  await addTemplates(page.request, 'Offer');
  await page.goto('/');
  const release = await holdRequests(page, '/api/templates/*');
  const sent = page.waitForRequest('/api/templates/*');
  await page.getByRole('button', {name: 'Delete Offer'}).click();
  await sent;
  await openRecycleBin(page);
  await expect(page.getByText('The recycle bin is empty.')).toBeVisible();
  return release;
}

test('forgets a deletion that finishes in the bin', async ({page}) => {
  const release = await openBinDuringDelete(page);
  release();
  await expect(page.getByRole('button', {name: 'Restore Offer'})).toBeVisible();
  await page.goBack();
  await expect(page.getByText('Add your first template')).toBeVisible();
  await expect(libraryMessage(page)).toHaveCount(0);
});

test('shows a deletion that finishes after returning', async ({page}) => {
  const release = await openBinDuringDelete(page);
  await page.goBack();
  await expect(page.getByRole('link', {name: 'Offer'})).toBeVisible();
  release();
  await expect(page.getByRole('button', {name: 'Undo'})).toBeVisible();
});
