import AxeBuilder from '@axe-core/playwright';
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {chooseFile, wordUpload} from './files';
import {addTemplates, storedUpload, test} from './library';
import {causesErrors, errorStatus} from './page-errors';

async function expectNoViolations(page: Page) {
  const scan = await new AxeBuilder({page})
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    // Fluent adds these hidden, focusable elements to manage focus. They
    // pass focus straight on, which axe cannot tell from a hidden control.
    .exclude('[data-tabster-dummy]')
    .analyze();
  expect(scan.violations).toStrictEqual([]);
}

/** A request that is never answered. */
function hold() {
  return undefined;
}

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(colorScheme, () => {
    // Without motion, a scan never sees a dialog that is still fading in.
    test.use({colorScheme, contextOptions: {reducedMotion: 'reduce'}});

    test('has no violations while loading or after a failure', async ({
      page,
    }) => {
      await page.route('/api/templates', hold);
      await page.goto('/');
      await expect(page.getByRole('progressbar')).toBeVisible();
      await expectNoViolations(page);

      await expect(page.getByRole('alert')).toBeVisible({timeout: 15_000});
      await expectNoViolations(page);
    });

    test('has no violations in an empty or filled library', async ({
      page,
      request,
    }) => {
      await page.goto('/');
      await expect(page.getByRole('heading', {level: 2})).toBeVisible();
      await expectNoViolations(page);

      await addTemplates(request, 'Offer', 'Invoice');
      await page.reload();
      await expect(page.getByRole('heading', {name: 'Offer'})).toBeVisible();
      await expectNoViolations(page);

      await page.getByRole('searchbox').fill('zz');
      await expectNoViolations(page);

      await page.getByRole('searchbox').fill('');
      await page.getByRole('button', {name: 'Delete Offer'}).click();
      await expect(page.getByRole('alertdialog')).toBeVisible();
      await expectNoViolations(page);
    });

    test('has no violations for a stored file and its fingerprint', async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'Invoice');
      await page.goto('/');
      await chooseFile(page, storedUpload('Invoice', 'Invoice copy.docx'));
      await expect(
        page.getByText('This template is already here.'),
      ).toBeVisible();
      await expectNoViolations(page);

      await page.getByRole('button', {name: /^Fingerprint /u}).click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await expectNoViolations(page);
    });

    test.describe(() => {
      // The file without fields is refused.
      test.use(causesErrors(errorStatus(422)));

      test('has no violations during and after uploads', async ({page}) => {
        await page.goto('/');
        await chooseFile(page, wordUpload('Empty.docx', 'No fields.'));
        await expect(
          page.getByText("Couldn't upload Empty.docx."),
        ).toBeVisible();
        await expectNoViolations(page);

        await chooseFile(page, wordUpload('Notes.docx', '{{a}}', '{{b'));
        await expect(page.getByText(/^Notes uploaded, with/u)).toBeVisible();
        await expectNoViolations(page);

        await page.route('/api/templates?*', hold);
        await chooseFile(page, wordUpload('Slow.docx'));
        await expect(page.getByRole('progressbar')).toBeVisible();
        await expectNoViolations(page);
      });
    });
  });
}
