/* Compares how the pages look with reference images made in CI. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';

function template(id: number, name: string, fields: number) {
  return {
    id: `00000000-0000-4000-8000-00000000000${id}`,
    name,
    may_delete: true,
    uploaded_by: null,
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

function deleted(id: number, name: string, daysLeft: number) {
  return {
    id: `00000000-0000-4000-8000-00000000000${id}`,
    name,
    may_delete: true,
    uploaded_by: null,
    deleted_at: '2026-12-20T12:00:00Z',
    days_left: daysLeft,
    size: 700_000,
    sha256: `${id}9720e17`.repeat(8),
  };
}

/** Opens a recycle bin whose content never changes. */
async function openBin(page: Page) {
  const binned = [
    deleted(1, 'Employment contract', 30),
    deleted(2, 'Offer letter for a new colleague in the Manila office', 1),
  ];
  await page.route('/api/recycle-bin', (route) =>
    route.fulfill({json: {templates: binned}}),
  );
  await page.goto('/recycle-bin');
  await expect(page.getByRole('listitem')).toHaveCount(2);
}

for (const {name, width, media} of looks) {
  test(`recycle bin looks the same: ${name}`, async ({page}) => {
    await page.setViewportSize({width, height: 720});
    await page.emulateMedia(media);
    await openBin(page);
    await expect(page).toHaveScreenshot(`bin-${name}.png`);
  });
}

test('question before deleting for good looks the same', async ({page}) => {
  await openBin(page);
  await page
    .getByRole('button', {name: 'Delete for good: Employment contract'})
    .click();
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await expect(page).toHaveScreenshot('purge-dialog.png');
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

const formFields = [
  {
    id: 'name:client',
    label: 'Client',
    occurrences: 3,
    type: 'text',
    start: '',
  },
  {
    id: 'name:start',
    label: 'Start date',
    occurrences: 1,
    type: 'date',
    date_format: null,
    start: '',
  },
  {
    id: 'name:office',
    label: 'Office',
    occurrences: 1,
    type: 'choice',
    allows_other: false,
    options: [{label: 'Manila', value: 'Manila'}],
    start: '',
  },
  {
    id: 'name:city',
    label: 'City',
    occurrences: 1,
    type: 'choice',
    allows_other: true,
    options: [{label: 'Leeds', value: 'Leeds'}],
    start: '',
  },
  {
    id: 'name:remote',
    label: 'Remote',
    occurrences: 1,
    type: 'checkbox',
    checked: false,
    differs: false,
  },
];

/** Opens a form whose content never changes. */
async function openFixedForm(page: Page) {
  const {id, name} = template(1, 'Employment contract', formFields.length);
  await page.route(`/api/templates/${id}`, (route) =>
    route.fulfill({
      json: {...template(1, name, 5), fields: formFields, notices: []},
    }),
  );
  await page.goto(`/templates/${id}`);
  await expect(page.getByRole('heading', {level: 1, name})).toBeFocused();
}

for (const {name, width, media} of looks.slice(0, 3)) {
  test(`form looks the same: ${name}`, async ({page}) => {
    await page.setViewportSize({width, height: 720});
    await page.emulateMedia(media);
    await openFixedForm(page);
    // The ring around a focused title is not drawn the same every time.
    await page.getByRole('button', {name: 'Close'}).focus();
    await expect(page).toHaveScreenshot(`form-${name}.png`);
  });
}

test('blank fields dialog looks the same', async ({page}) => {
  await openFixedForm(page);
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await expect(page.getByRole('button', {name: 'Keep editing'})).toBeFocused();
  await expect(page).toHaveScreenshot('blank-fields-dialog.png');
});
