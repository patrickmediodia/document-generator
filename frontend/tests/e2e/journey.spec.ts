import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {chooseFile, draggedFile, test, wordUpload} from './library';

/** Collects what goes wrong and every host the page asks. */
function watch(page: Page) {
  const errors: string[] = [];
  const hosts = new Set<string>();
  page.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (request) => hosts.add(new URL(request.url()).host));
  return {errors, hosts};
}

async function expectBothUploaded(page: Page) {
  await chooseFile(
    page,
    wordUpload('Invoice.docx', '{{client}}', '{{total}}', '{{a', '{{b'),
  );
  await expect(
    page.getByText('Invoice uploaded, with 2 items to check.'),
  ).toBeVisible();
  await expect(page.getByText('2 fields found.')).toBeVisible();

  await page.locator('body').dispatchEvent('drop', {
    dataTransfer: await draggedFile(page, 'Offer letter.docx'),
  });
  await expect(page.getByText('Offer letter uploaded.')).toBeVisible();
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer letter',
    'Invoice',
  ]);
}

test('uploads, searches, survives a reload and deletes', async ({
  page,
  baseURL,
}) => {
  const {errors, hosts} = watch(page);
  await page.goto('/');
  await expect(
    page.getByRole('heading', {name: 'Add your first template'}),
  ).toBeVisible();
  await expectBothUploaded(page);

  await page.getByRole('searchbox', {name: 'Search templates'}).fill('INV');
  await expect(page.getByRole('status')).toHaveText('1 of 2 templates');
  await page.reload();
  await expect(page.getByRole('status')).toHaveText('2 templates');

  await page.getByRole('button', {name: 'Delete Invoice'}).click();
  await page.getByRole('button', {name: 'Delete', exact: true}).click();
  await expect(page.getByText('Invoice deleted.')).toBeVisible();
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer letter',
  ]);

  // eslint-disable-next-line playwright/no-networkidle -- Only a quiet network shows that no late request leaves the host.
  await page.waitForLoadState('networkidle');
  expect(errors).toStrictEqual([]);
  expect([...hosts]).toStrictEqual([new URL(baseURL ?? '').host]);
});

test('lets no other local origin read the API', async ({request}) => {
  const response = await request.get('/api/templates', {
    headers: {origin: 'http://localhost:9999'},
  });

  expect(response.status()).toBe(200);
  expect(response.headers()).not.toHaveProperty('access-control-allow-origin');
});
