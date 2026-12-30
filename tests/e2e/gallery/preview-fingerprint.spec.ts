/* Checks access to the original upload while inspecting a preview. */
import {createHash} from 'node:crypto';
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addTemplates, storedUpload, test} from '../helpers/library';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {previewPdf} from '../helpers/preview-pdf';

function hashOf(name: string) {
  return createHash('sha256')
    .update(storedUpload(name, name).buffer)
    .digest('hex');
}

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function card(page: Page) {
  return page.getByRole('group', {name: 'Fingerprint'});
}

const pdf = {body: previewPdf, contentType: 'application/pdf'};

async function tabWithinCard(page: Page) {
  await page.keyboard.press('Tab');
  await expect(button(page, 'Copy fingerprint')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(button(page, 'Hide fingerprint')).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(button(page, 'Copy fingerprint')).toBeFocused();
}

function reader(page: Page) {
  return page.getByRole('region', {name: 'Preview', exact: true});
}

async function geometry(page: Page) {
  return reader(page).evaluate((region) => ({
    bounds: [
      region.getBoundingClientRect().x,
      region.getBoundingClientRect().y,
      region.clientWidth,
      region.clientHeight,
    ],
    top: region.scrollTop,
    left: region.scrollLeft,
    width: region.scrollWidth,
    height: region.scrollHeight,
  }));
}

async function copyAndScroll(page: Page) {
  await expect(card(page)).not.toContainText(/sha/iu);
  await expect(card(page).getByRole('code')).toHaveText(hashOf('Invoice'));
  await button(page, 'Copy fingerprint').click();
  await expect(card(page).getByRole('status')).toHaveText('Copied');
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    hashOf('Invoice'),
  );
  await reader(page).hover({position: {x: 100, y: 200}});
  await page.mouse.wheel(0, 125);
  await expect.poll(async () => (await geometry(page)).top).toBeGreaterThan(40);
  await expect(card(page)).toBeVisible();
}

async function failFirstAttempt(page: Page) {
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  let attempts = 0;
  await page.route('**/pdfs', async (route) => {
    attempts += 1;
    if (attempts === 1) {
      await held;
      await route.fulfill({body: 'invalid'});
    } else {
      await route.fulfill(pdf);
    }
  });
  return {release, count: () => attempts};
}

async function dismissWhileHovering(page: Page) {
  const trigger = button(page, 'Fingerprint');
  await expect(trigger).toBeVisible();
  await trigger.hover();
  await expect(card(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(card(page)).toBeHidden();
  await expect(button(page, 'Close')).toBeFocused();
}

test('opens by keyboard and closes before the preview', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await page.route('**/pdfs', async (route) => route.fulfill(pdf));
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await link.press('Enter');
  const trigger = button(page, 'Fingerprint');
  await dismissWhileHovering(page);
  await trigger.press('Enter');
  await tabWithinCard(page);
  await page.keyboard.press('Escape');
  await expect(card(page)).toBeHidden();
  await expect(trigger).toBeFocused();
  await trigger.press('Space');
  await expect(card(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await expect(link).toBeFocused();
});

async function checkPosition(page: Page, width: number) {
  const trigger = button(page, 'Fingerprint');
  const before = await geometry(page);
  await trigger.hover();
  await expect(card(page)).toBeVisible();
  await expect(button(page, 'Zoom in')).toBeFocused();
  const bounds = await card(page).evaluate((node) => {
    const rect = node.getBoundingClientRect();
    return {
      x: rect.x,
      y: rect.y,
      right: rect.right,
      width: rect.width,
      overflow: node.scrollWidth - node.clientWidth,
    };
  });
  expect(bounds.width).toBeLessThanOrEqual(Math.min(300, width - 32));
  expect(bounds.x).toBeGreaterThan(0);
  expect(bounds.right).toBeLessThan(width);
  expect(bounds.overflow).toBe(0);
  await page.mouse.move(bounds.x + 75, bounds.y + 20, {steps: 16});
  await expect(card(page).getByRole('code')).toBeVisible();
  expect(await geometry(page)).toStrictEqual(before);
  await trigger.click();
  await button(page, 'Close').hover();
  await expect(card(page)).toBeVisible();
  await button(page, 'Hide fingerprint').click();
  await expect(trigger).toBeFocused();
  expect(await geometry(page)).toStrictEqual(before);
}

for (const width of [320, 1280]) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test.describe(() => {
      test.use({
        viewport: {width, height: width === 320 ? 568 : 800},
        colorScheme,
        permissions: ['clipboard-read', 'clipboard-write'],
      });
      test(`keeps the zoomed page in place at ${width} in ${colorScheme}`, async ({
        page,
        request,
      }) => {
        await addTemplates(request, 'Invoice');
        await page.route('**/pdfs', async (route) => route.fulfill(pdf));
        await page.goto('/');
        const calls: string[] = [];
        page.on('request', (requestEvent) => {
          if (requestEvent.url().includes('/api/')) {
            calls.push(requestEvent.url());
          }
        });
        await page.getByRole('link', {name: 'Invoice'}).click();
        await expect(reader(page)).toContainText('First page');
        const fit = await geometry(page);
        await button(page, 'Zoom in').click();
        await expect
          .poll(async () => (await geometry(page)).width)
          .toBeGreaterThan(fit.width);
        await reader(page).evaluate((region) => region.scrollTo(10, 40));
        await checkPosition(page, width);
        await button(page, 'Fingerprint').click();
        await copyAndScroll(page);
        expect(calls).toHaveLength(1);
        await button(page, 'Use this template').click();
        await expectForm(page, 'Invoice');
      });
    });
  }
}

async function manualCopy(page: Page) {
  await button(page, 'Copy fingerprint').click();
  await expect(card(page).getByRole('status')).toHaveText(
    'Select the fingerprint to copy it manually.',
  );
  const selection = await card(page)
    .getByRole('code')
    .evaluate((code) => {
      window.getSelection()?.selectAllChildren(code);
      return window.getSelection()?.toString();
    });
  expect(selection).toBe(hashOf('Offer'));
}

test.describe(() => {
  test.use({hasTouch: true, viewport: {width: 320, height: 568}});
  test('keeps the upload available by touch during loading, failure and retry', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Offer');
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', {value: undefined});
    });
    const attempt = await failFirstAttempt(page);
    await page.goto('/');
    await page.getByRole('link', {name: 'Offer'}).tap();
    await button(page, 'Fingerprint').tap();
    await expect(card(page).getByRole('code')).toHaveText(hashOf('Offer'));
    attempt.release();
    await expect(button(page, 'Try again')).toBeVisible();
    await manualCopy(page);
    await button(page, 'Try again').tap();
    await expect(card(page)).toBeHidden();
    await button(page, 'Fingerprint').tap();
    await expect(card(page).getByRole('status')).toContainText('Uploaded');
    await expect(reader(page)).toContainText('First page');
    expect(attempt.count()).toBe(2);
    await button(page, 'Close').tap();
    await expect(page.getByRole('link', {name: 'Offer'})).toBeFocused();
  });
});

test.describe(() => {
  test.use(causesErrors(noAnswer));
  test('allows manual selection when the viewer fails to load and copying is denied', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Offer');
    await page.addInitScript(() => {
      navigator.clipboard.writeText = async () =>
        Promise.reject(new DOMException('Denied', 'NotAllowedError'));
    });
    await page.route('**/pdfs', async (route) => route.fulfill(pdf));
    await page.route(/\/adapter-[^/]+\.js$/u, async (route) => route.abort());
    await page.goto('/');
    await page.getByRole('link', {name: 'Offer'}).click();
    await expect(button(page, 'Try again')).toBeVisible();
    await button(page, 'Fingerprint').click();
    await manualCopy(page);
    await button(page, 'Use this template').click();
    await expectForm(page, 'Offer');
  });
});

test('discards late clipboard feedback after a switch', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice', 'Offer');
  await page.route('/api/templates', async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replace(
      /"uploaded_at":"[^"]+"/u,
      '"uploaded_at":"2020-01-01T12:00:00Z"',
    );
    await route.fulfill({response, body});
  });
  await page.route('**/pdfs', async (route) => route.fulfill(pdf));
  await page.addInitScript(() => {
    navigator.clipboard.writeText = () =>
      new Promise<void>((resolve) => {
        window.addEventListener('written', () => resolve(), {once: true});
      });
  });
  await page.goto('/');
  await page.getByRole('link', {name: 'Offer'}).click();
  await button(page, 'Fingerprint').click();
  await expect(card(page).getByRole('code')).toHaveText(hashOf('Offer'));
  const firstDate = await card(page).getByRole('status').innerText();
  await button(page, 'Copy fingerprint').click();
  await button(page, 'Close').click();
  await page.getByRole('link', {name: 'Invoice'}).click();
  await button(page, 'Fingerprint').click();
  await expect(card(page).getByRole('code')).toHaveText(hashOf('Invoice'));
  await page.evaluate(() => window.dispatchEvent(new Event('written')));
  await expect(card(page).getByRole('status')).toContainText('Uploaded');
  await expect(card(page).getByRole('status')).not.toHaveText(firstDate);
});
