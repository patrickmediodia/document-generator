/* Follows a file's hash, from a card to the message about a stored file. */
import {createHash} from 'node:crypto';

import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {holdRequests} from '../helpers/hold-requests';
import {chooseFile} from '../helpers/files';
import {
  addTemplates,
  deleteForGood,
  storedUpload,
  test,
} from '../helpers/library';
import {libraryMessage} from '../helpers/library-message';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

import {chooseView, openRecycleBin} from '../helpers/toolbar';

function hashOf(content: Uint8Array) {
  return createHash('sha256').update(content).digest('hex');
}

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

const invoice = storedUpload('Invoice', 'Invoice copy.docx');
const hash = hashOf(invoice.buffer);
const fingerprint = `Fingerprint ${hash.slice(0, 8)} of Invoice`;

test.describe(() => {
  test.use({permissions: ['clipboard-read', 'clipboard-write']});

  for (const view of ['Gallery', 'Table']) {
    test(`shows and copies the whole hash with the keyboard in ${view}`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'Invoice');
      const response = await page.goto('/');
      // Copying has to work under the content security policy.
      expect(response?.headers()['content-security-policy']).toContain(
        "default-src 'none'",
      );

      await chooseView(page, view);
      await button(page, fingerprint).press('Enter');
      const dialog = page.getByRole('dialog', {
        name: 'Fingerprint of "Invoice"',
      });
      await expect(button(page, 'Close')).toBeFocused();
      await page.keyboard.press('Tab');
      await page.keyboard.press('Enter');

      await expect(dialog.getByRole('status')).toHaveText(
        'Fingerprint copied.',
      );
      const copied = await page.evaluate(() => navigator.clipboard.readText());
      expect(copied).toBe(hash);
      await page.keyboard.press('Escape');
      await expect(dialog).toBeHidden();
      await expect(button(page, fingerprint)).toBeFocused();
      await page.keyboard.press('Enter');
      await button(page, 'Close').press('Enter');
      await expect(button(page, fingerprint)).toBeFocused();
    });
  }
});

test('says that copying was refused, and leaves the hash to select', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.addInitScript(() => {
    navigator.clipboard.writeText = async () =>
      Promise.reject(new DOMException('No.', 'NotAllowedError'));
  });
  await page.goto('/');
  await button(page, fingerprint).click();

  await button(page, 'Copy fingerprint').click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('status')).toHaveText(
    "The browser didn't copy it. Select the characters and copy them yourself.",
  );
  const selected = await dialog.getByRole('code').evaluate((code) => {
    window.getSelection()?.selectAllChildren(code);
    return window.getSelection()?.toString();
  });
  expect(selected).toBe(hash);
});

test('shows the stored template to someone who uploads it again', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
  // A colleague adds one after the page was loaded.
  await addTemplates(request, 'Offer');
  await page.getByRole('searchbox').fill('zz');

  await chooseFile(page, storedUpload('Offer', 'Copy of offer.docx'));

  await expect(libraryMessage(page)).toContainText(
    'This template is already here. It is called "Offer"',
  );
  await expect(libraryMessage(page)).toContainText(
    'Your file "Copy of offer.docx" has the same fingerprint',
  );
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer',
    'Invoice',
  ]);
  await expect(page.getByRole('searchbox')).toHaveValue('');
  await button(page, 'Show template').press('Enter');
  await expect(page.getByRole('heading', {name: 'Offer'})).toBeFocused();
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('keeps a newer upload after a late Show template answer', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Invoice');
    await page.goto('/');
    await chooseFile(page, invoice);
    await expect(button(page, 'Show template')).toBeVisible();
    const release = await holdRequests(page, '/api/templates/*');
    const sent = page.waitForRequest('/api/templates/*');
    await button(page, 'Show template').click();
    const url = (await sent).url();
    const id = url.slice(url.lastIndexOf('/') + 1);
    await deleteForGood(request, id);
    await chooseFile(page, storedUpload('Offer', 'Offer.docx'));
    const uploaded = page.getByText('Offer uploaded.');
    await expect(uploaded).toBeVisible();
    const answer = page.waitForResponse(url);
    release();
    expect((await answer).status()).toBe(404);
    await expect(page.getByRole('link', {name: 'Invoice'})).toBeHidden();
    await expect(uploaded).toBeVisible();
  });

  test('offers to upload again when the template was just deleted', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Invoice');
    await page.goto('/');
    await chooseFile(page, invoice);
    await expect(button(page, 'Show template')).toBeVisible();
    const listed: unknown = await (await request.get('/api/templates')).json();
    const id = /"id":"(?<id>[^"]+)"/u.exec(JSON.stringify(listed))?.groups?.id;
    await deleteForGood(request, id ?? '');

    await button(page, 'Show template').press('Enter');

    await expect(libraryMessage(page)).toContainText(
      '"Invoice" was deleted for good. You can upload your file again.',
    );
    await expect(libraryMessage(page)).toBeFocused();
    await button(page, 'Upload again').press('Enter');
    await expect(
      page.getByText('Invoice copy uploaded.', {exact: true}),
    ).toBeVisible();
  });
});

test('says that the file is in the recycle bin', async ({page, request}) => {
  await addTemplates(request, 'Invoice');
  const listed: unknown = await (await request.get('/api/templates')).json();
  const id = /"id":"(?<id>[^"]+)"/u.exec(JSON.stringify(listed))?.groups?.id;
  await request.delete(`/api/templates/${id ?? ''}`);
  await page.goto('/');

  await chooseFile(page, invoice);

  await expect(libraryMessage(page)).toContainText(
    'This template is in the recycle bin. It is called "Invoice" and was deleted on',
  );
  await expect(page.getByRole('heading', {name: 'Invoice'})).toHaveCount(0);
  await openRecycleBin(page);
  await button(page, 'Restore Invoice').click();
  await expect(page.getByText('"Invoice" is back.')).toBeVisible();
  await page.goBack();
  await expect(page.getByRole('link', {name: 'Invoice'})).toBeVisible();
  await expect(libraryMessage(page)).toHaveCount(0);
});

test.describe(() => {
  test.use(causesErrors(noAnswer));

  test('says after trying again that the file is in the library', async ({
    page,
  }) => {
    await page.goto('/');
    // The API stores the file, and the answer is lost.
    await page.route(
      '/api/templates?*',
      async (route) => {
        await route.fetch();
        await route.abort();
      },
      {times: 1},
    );
    await chooseFile(page, invoice);
    await expect(
      page.getByText('You can try again: the same file is never stored twice.'),
    ).toBeVisible();

    await button(page, 'Try again').press('Enter');

    await expect(libraryMessage(page)).toContainText(
      'Your file is in the library. It is called "Invoice copy". 2 fields found.',
    );
    await expect(page.getByRole('heading', {level: 2})).toHaveText([
      'Invoice copy',
    ]);
  });
});
