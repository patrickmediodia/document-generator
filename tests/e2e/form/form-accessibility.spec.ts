import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectNoViolations} from '../helpers/axe';
import {download, openForm} from '../helpers/form-template';
import {test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

/** Waits for a request that is never answered. */
function hold() {
  return undefined;
}

async function expectFillingClean(page: Page) {
  await expectNoViolations(page);

  await page.getByRole('textbox', {name: 'Client'}).fill('a'.repeat(10_001));
  await button(page, 'Download Word file').click();
  await expect(page.getByText('Check 1 field.', {exact: true})).toBeVisible();
  await expectNoViolations(page);
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');

  for (const name of ['Office', 'City']) {
    await page.getByRole('combobox', {name}).click();
    await expect(page.getByRole('listbox')).toBeVisible();
    await expectNoViolations(page);
    await page.keyboard.press('Escape');
  }
}

/** A dialog over the drawer, whose title is a question. */
function question(page: Page) {
  return page.getByRole('dialog', {name: /\?$/u});
}

async function expectDialogsClean(page: Page) {
  await button(page, 'Download Word file').click();
  await expect(question(page)).toBeVisible();
  await expectNoViolations(page);
  await download(page, async () => {
    await button(page, 'Download').click();
  });
  await expect(
    page.getByText('Offer.docx downloaded.', {exact: true}),
  ).toBeVisible();
  await expectNoViolations(page);

  await button(page, 'Clear answers').click();
  await expect(question(page)).toBeVisible();
  await expectNoViolations(page);
}

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(colorScheme, () => {
    // Without motion, a scan never sees a dialog that is still fading in.
    test.use({colorScheme, contextOptions: {reducedMotion: 'reduce'}});

    test('has no violations while a form is filled in', async ({
      page,
      request,
    }) => {
      await openForm(page, request);

      await expectFillingClean(page);
      await expectDialogsClean(page);
    });

    test.describe(() => {
      test.use(causesErrors(errorStatus(503), errorStatus(404)));

      test('has no violations when a form cannot be made or found', async ({
        page,
        request,
      }) => {
        await openForm(page, request, {text: ['Client']});
        await page.getByRole('textbox', {name: 'Client'}).fill('Ada');
        await page.route('/api/templates/*/documents', (route) =>
          route.fulfill({
            status: 503,
            json: {code: 'server_busy', message: 'Try again soon.'},
          }),
        );
        await button(page, 'Download Word file').click();
        await expect(page.getByText('Try again soon.')).toBeVisible();
        await expectNoViolations(page);

        await button(page, 'Close').click();
        await expect(button(page, 'Discard answers')).toBeVisible();
        await expectNoViolations(page);
        await button(page, 'Discard answers').click();
        await expect(page.getByRole('dialog')).toBeHidden();
        await page.goto('/templates/00000000-0000-4000-8000-000000000000');
        await expect(
          page.getByRole('heading', {
            name: 'This template was deleted for good',
          }),
        ).toBeVisible();
        await expectNoViolations(page);
      });
    });

    test('has no violations while a template loads', async ({page}) => {
      await page.route('/api/templates/*', hold);
      await page.goto('/templates/00000000-0000-4000-8000-000000000000');
      await expect(page.getByRole('progressbar')).toBeVisible();
      await expectNoViolations(page);
    });
  });
}
