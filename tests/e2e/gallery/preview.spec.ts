/* Checks recovery and form access when the blank preview fails. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {test} from '../helpers/converter';
import {wordDocument} from '../helpers/word-file';
import {addDocument, addTemplates} from '../helpers/library';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {pdfResponse, servePreview} from '../helpers/preview-pdf';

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
  await servePreview(page, async (route) => {
    attempts += 1;
    await route.fulfill(
      pdfResponse(attempts === 2 ? undefined : '%PDF-1.4 damaged'),
    );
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
  await page.route('**/preview', () => {
    attempts += 1;
  });
  await page.clock.install();
  await page.goto('/');
  await page.getByRole('link', {name: 'Offer'}).click();
  await expect.poll(() => attempts).toBe(1);
  await expect(page.getByText('Loading the preview…')).toBeVisible();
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
    await servePreview(page);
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

async function expectCleared(page: Page) {
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByText('First page')).toHaveCount(0);
  expect(
    await page.evaluate(() => document.querySelectorAll('canvas').length),
  ).toBe(0);
}

test('closes on a failed display check without revealing the pages', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await servePreview(page, undefined, 200);
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  const checked = page.waitForRequest(
    (sent) => sent.headers()['x-preview-check'] !== undefined,
  );
  await link.press('Enter');
  await checked;
  await expect(link).toBeFocused();
  await expectCleared(page);
});

function recordEvents(page: Page) {
  const events: string[] = [];
  page.on('download', () => events.push('download'));
  page.on('frameattached', () => events.push('frame'));
  page.on('request', (sent) => {
    const url = new URL(sent.url());
    if (url.pathname.startsWith('/api/')) {
      events.push(`${sent.method()} ${url.pathname}${url.search}`);
    }
  });
  return events;
}

test('clears a stored preview on blur and never reloads on focus', async ({
  page,
  request,
  startConverter,
}) => {
  const converter = await startConverter('convert');
  const id = await addDocument(request, 'Offer', wordDocument('To {{client}}'));
  const path = `/api/templates/${id}/preview`;
  await expect
    .poll(
      async () =>
        (await request.get(path, {headers: {'X-Preview': '1'}})).status(),
      {timeout: 15_000},
    )
    .toBe(200);
  await converter.stop();
  const events = recordEvents(page);
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await expect(link).toBeVisible();
  expect(events).toStrictEqual(['GET /api/templates']);
  await link.press('Enter');
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect(link).toBeFocused();
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expectCleared(page);
  expect(events).toStrictEqual([
    'GET /api/templates',
    `GET ${path}`,
    `GET ${path}`,
  ]);
});
