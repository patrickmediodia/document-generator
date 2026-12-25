/* Compares how the gallery looks with reference images made in CI. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {test} from './library';
import {causesErrors, errorStatus} from './page-errors';

function template(id: number, name: string, fields: number) {
  return {
    id: `00000000-0000-4000-8000-00000000000${id}`,
    name,
    uploaded_at: '2026-12-20T12:00:00Z',
    sha256: `${id}9720e17`.repeat(8),
    field_count: fields,
  };
}

const templates = [
  template(1, 'Employment contract', 12),
  template(2, 'Invoice', 3),
  template(3, 'Offer letter for a new colleague in the Manila office', 1),
];

// The same dates on every computer.
test.use({locale: 'en-GB', timezoneId: 'UTC'});

/** Opens a gallery whose content never changes. */
async function openGallery(page: Page) {
  await page.route('/api/templates', (route) =>
    route.fulfill({json: {templates}}),
  );
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
}

const looks = [
  {name: 'light', width: 1280, media: {colorScheme: 'light'}},
  {name: 'dark', width: 1280, media: {colorScheme: 'dark'}},
  {name: 'narrow', width: 320, media: {colorScheme: 'light'}},
  {name: 'forced-colors', width: 1280, media: {forcedColors: 'active'}},
] as const;

for (const {name, width, media} of looks) {
  test(`gallery looks the same: ${name}`, async ({page}) => {
    await page.setViewportSize({width, height: 720});
    await page.emulateMedia(media);
    await openGallery(page);
    await expect(page).toHaveScreenshot(`gallery-${name}.png`);
  });
}

test('delete dialog looks the same', async ({page}) => {
  await openGallery(page);
  await page.getByRole('button', {name: 'Delete Invoice'}).click();
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await expect(page).toHaveScreenshot('delete-dialog.png');
});

test('empty gallery looks the same', async ({page}) => {
  await page.route('/api/templates', (route) =>
    route.fulfill({json: {templates: []}}),
  );
  await page.goto('/');
  await expect(
    page.getByRole('heading', {name: 'Add your first template'}),
  ).toBeVisible();
  await expect(page).toHaveScreenshot('gallery-empty.png');
});

test.describe(() => {
  test.use(causesErrors(errorStatus(500)));

  test('list that failed to load looks the same', async ({page}) => {
    await page.route('/api/templates', (route) => route.fulfill({status: 500}));
    await page.goto('/');
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page).toHaveScreenshot('gallery-load-failed.png');
  });
});
