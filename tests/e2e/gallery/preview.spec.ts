/* Checks recovery and form access when the blank preview fails. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addTemplates, test} from '../helpers/library';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {previewPdf} from '../helpers/preview-pdf';

const failure = 'Preview unavailable. You can still open the form.';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

test('retries a damaged PDF once and can use the form after failure', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  let attempts = 0;
  await page.route('**/pdfs', async (route) => {
    attempts += 1;
    await route.fulfill({
      contentType: 'application/pdf',
      body: attempts === 2 ? previewPdf : '%PDF-1.4 damaged',
    });
  });
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await link.click();
  await expect(page.getByRole('alert')).toHaveText(failure);
  await expect(page.getByRole('region', {name: 'Preview'})).toHaveCount(0);
  expect(attempts).toBe(1);
  await button(page, 'Try again').press('Enter');
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await expect(button(page, 'Close')).toBeFocused();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.keyboard.press('Escape');
  await link.click();
  await expect(page.getByRole('alert')).toHaveText(failure);
  await button(page, 'Use this template').click();
  await expectForm(page, 'Offer');
  expect(attempts).toBe(3);
});

test('times out while loading the preview and never retries automatically', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  let attempts = 0;
  await page.route('**/pdfs', () => {
    attempts += 1;
  });
  await page.clock.install();
  await page.goto('/');
  await page.getByRole('link', {name: 'Offer'}).click();
  await expect.poll(() => attempts).toBe(1);
  await expect(page.getByText('Making the preview…')).toBeVisible();
  await page.clock.fastForward(60_000);
  await expect(page.getByRole('alert')).toHaveText(failure);
  await page.clock.fastForward(120_000);
  await expect(button(page, 'Try again')).toBeVisible();
  expect(attempts).toBe(1);
});

test.describe(() => {
  test.use(causesErrors(noAnswer));
  test('can select text after retrying a failed viewer stylesheet', async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width: 320, height: 568});
    await addTemplates(request, 'Offer');
    await page.route('**/pdfs', async (route) =>
      route.fulfill({body: previewPdf, contentType: 'application/pdf'}),
    );
    await page.goto('/');
    await page.route('**/*.css', async (route) => route.abort(), {times: 1});
    await page.getByRole('link', {name: 'Offer'}).click();
    await expect(page.getByRole('alert')).toHaveText(failure);
    await button(page, 'Try again').press('Enter');
    const line = page
      .getByRole('region', {name: 'Preview'})
      .getByText('First page');
    await expect(line).toBeInViewport();
    await line.dblclick({position: {x: 4, y: 6}});
    expect(
      await page.evaluate(() => window.getSelection()?.toString().trim()),
    ).toBe('First');
  });
});
