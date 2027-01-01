/* Checks fingerprint access from gallery cards and the preview. */
import {createHash} from 'node:crypto';
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addTemplates, storedUpload, test} from '../helpers/library';
import {waitForMotion} from '../helpers/motion';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {pdfResponse, servePreview} from '../helpers/preview-route';

function hashOf(name: string) {
  return createHash('sha256')
    .update(storedUpload(name, name).buffer)
    .digest('hex');
}

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function panel(page: Page) {
  return page.getByRole('group', {name: 'Fingerprint'});
}

async function tabWithinPanel(page: Page) {
  await page.keyboard.press('Tab');
  await expect(button(page, 'Copy fingerprint')).toBeFocused();
  await expect(page.getByRole('tooltip')).toHaveText('Copy fingerprint');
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
  await expect(panel(page)).not.toContainText(/sha/iu);
  await expect(panel(page).getByRole('code')).toHaveText(hashOf('Invoice'));
  await button(page, 'Copy fingerprint').click();
  await expect(panel(page).getByRole('status')).toHaveText('Copied');
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    hashOf('Invoice'),
  );
  await reader(page).hover({position: {x: 100, y: 200}});
  await page.mouse.wheel(0, 125);
  await expect.poll(async () => (await geometry(page)).top).toBeGreaterThan(40);
  await expect(panel(page)).toBeVisible();
}

async function failFirstAttempt(page: Page) {
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  let attempts = 0;
  await servePreview(page, async (route) => {
    attempts += 1;
    if (attempts === 1) {
      await held;
      await route.fulfill({body: 'invalid'});
    } else {
      await route.fulfill(pdfResponse());
    }
  });
  return {release, count: () => attempts};
}

async function dismissWhileHovering(page: Page) {
  const trigger = button(page, 'Fingerprint');
  await expect(trigger).toBeVisible();
  await trigger.hover();
  await expect(panel(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel(page)).toBeHidden();
  await expect(button(page, 'Close')).toBeFocused();
}

test('opens by keyboard and closes before the preview', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await servePreview(page);
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await link.press('Enter');
  const trigger = button(page, 'Fingerprint');
  await dismissWhileHovering(page);
  await trigger.press('Enter');
  await tabWithinPanel(page);
  await page.keyboard.press('Escape');
  await expect(panel(page)).toBeHidden();
  await expect(trigger).toBeFocused();
  await trigger.press('Space');
  await expect(panel(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await expect(link).toBeFocused();
});

async function boundsOf(target: Locator) {
  return target.evaluate((element) => {
    const {left, right, top, bottom} = element.getBoundingClientRect();
    return {left, right, top, bottom};
  });
}

async function expectTitle(page: Page, name: string) {
  const dialog = page.getByRole('dialog');
  await expect(dialog).toHaveAccessibleName(`Preview of ${name}`);
  const title = dialog.getByRole('heading', {level: 2});
  await expect(title).toHaveText(name);
  return title;
}

async function expectContents(page: Page) {
  const group = panel(page);
  const heading = group.getByRole('heading', {name: 'Fingerprint'});
  const copy = button(page, 'Copy fingerprint');
  const hide = button(page, 'Hide fingerprint');
  const code = group.getByRole('code');
  await expect(code).toHaveText(hashOf('Invoice'));
  await expect(group).not.toContainText('Uploaded');
  await expect(group.getByRole('button')).toHaveText(['', '']);
  await expect(group).toBeInViewport({ratio: 1});
  const title = await boundsOf(heading);
  const first = await boundsOf(copy);
  const last = await boundsOf(hide);
  expect(title.right).toBeLessThanOrEqual(first.left);
  expect(title.bottom).toBeGreaterThan(first.top);
  expect(first.right).toBeLessThanOrEqual(last.left);
  expect(first.top).toBe(last.top);
  expect((await boundsOf(code)).top).toBeGreaterThanOrEqual(last.bottom);
}

async function expectPanel(page: Page, trigger: Locator, width: number) {
  await expectContents(page);
  const bounds = await panel(page).evaluate((node) => {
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
  const icon = await boundsOf(trigger);
  expect(bounds.right).toBeCloseTo(Math.max(icon.right, bounds.width + 8), 0);
  await page.mouse.move(bounds.right - 75, bounds.y + 20, {steps: 16});
  await expect(panel(page).getByRole('code')).toBeVisible();
  await button(page, 'Copy fingerprint').hover();
  await expect(page.getByRole('tooltip')).toHaveText('Copy fingerprint');
}

async function copyFromCard(page: Page, trigger: Locator) {
  await trigger.focus();
  await expect(panel(page).getByRole('code')).toHaveText(hashOf('Invoice'));
  await trigger.press('Space');
  await tabWithinPanel(page);
  await page.keyboard.press('Enter');
  await expect(panel(page).getByRole('status')).toHaveText('Copied');
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    hashOf('Invoice'),
  );
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
  await expect(panel(page)).toBeHidden();
  await trigger.press('Enter');
  await expect(panel(page)).toBeVisible();
  await trigger.press('Enter');
  await expect(panel(page)).toBeHidden();
  await expect(page.getByRole('dialog')).toBeHidden();
}

async function expectCardPosition(page: Page, trigger: Locator, width: number) {
  const item = page.getByRole('listitem').filter({has: trigger});
  await expect(trigger).toHaveText('');
  const card = await boundsOf(item);
  const icon = await boundsOf(trigger);
  const remove = button(page, 'Delete Invoice');
  const trash = await boundsOf(remove);
  expect(card.right - icon.right).toBe(width < 480 ? 4 : 8);
  expect(trash.top - icon.bottom).toBeGreaterThanOrEqual(8);
  expect(icon.top - card.top).toBe(8);
  await remove.click({trial: true});
  await remove.hover();
  const tooltip = page.getByRole('tooltip');
  await expect(tooltip).toHaveText('Delete');
  const hint = await boundsOf(tooltip);
  expect(hint.right < icon.left - 2 || hint.top > icon.bottom + 2).toBe(true);
  // A tooltip stays open under a pointer that reaches it before it closes.
  await page.mouse.move(0, 0);
  await expect(tooltip).toBeHidden();
}

async function inspectCard(page: Page, width: number) {
  const trigger = button(
    page,
    `Fingerprint ${hashOf('Invoice').slice(0, 8)} of Invoice`,
  );
  await expectCardPosition(page, trigger, width);
  const search = page.getByRole('searchbox');
  await search.focus();
  await trigger.hover();
  await expectPanel(page, trigger, width);
  await expect(search).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(panel(page)).toBeHidden();
  await expect(search).toBeFocused();
  await trigger.hover();
  await expect(panel(page)).toBeVisible();
  await search.hover();
  await expect(panel(page)).toBeHidden();
  await copyFromCard(page, trigger);
}

async function checkPosition(page: Page, width: number) {
  const trigger = button(page, 'Fingerprint');
  const before = await geometry(page);
  await trigger.hover();
  await expect(trigger).toHaveText('');
  const title = await expectTitle(page, 'Invoice');
  const icon = await boundsOf(trigger);
  expect(icon.left).toBeGreaterThan((await boundsOf(title)).right);
  const dialog = await boundsOf(page.getByRole('dialog'));
  expect(dialog.right - icon.right).toBeLessThan(32);
  expect(icon.top - dialog.top).toBeLessThan(32);
  await expectPanel(page, trigger, width);
  await expect(button(page, 'Zoom in')).toBeFocused();
  expect(await geometry(page)).toStrictEqual(before);
  await trigger.click();
  await button(page, 'Close').hover();
  await expect(panel(page)).toBeVisible();
  await button(page, 'Hide fingerprint').click();
  await expect(trigger).toBeFocused();
  expect(await geometry(page)).toStrictEqual(before);
}

for (const width of [320, 479, 480, 1280]) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test.describe(() => {
      test.use({
        viewport: {width, height: width === 320 ? 568 : 800},
        colorScheme,
        permissions: ['clipboard-read', 'clipboard-write'],
      });
      test(`keeps a long title beside the fingerprint at ${width} in ${colorScheme}`, async ({
        page,
        request,
      }) => {
        const name = 'Departmental Quarterly Report 2026 تقرير';
        await addTemplates(request, name);
        await servePreview(page);
        await page.goto('/');
        await page.getByRole('link', {name}).click();
        await expect(button(page, 'Close')).toBeFocused();
        await waitForMotion(page);
        const title = await expectTitle(page, `\u2068${name}\u2069`);
        const icon = await boundsOf(button(page, 'Fingerprint'));
        const heading = await boundsOf(title);
        expect(icon.left - heading.right).toBeGreaterThanOrEqual(8);
        expect(
          await page
            .getByRole('dialog')
            .evaluate((node) => node.scrollWidth - node.clientWidth),
        ).toBe(0);
        await expect(title).toBeInViewport({ratio: 1});
      });
      test(`reads and copies a card without requesting a PDF at ${width} in ${colorScheme}`, async ({
        page,
        request,
      }) => {
        await addTemplates(request, 'Offer', 'Invoice');
        const calls: string[] = [];
        page.on('request', (sent) => {
          if (sent.url().endsWith('/preview')) {
            calls.push(sent.url());
          }
        });
        await page.goto('/');
        await inspectCard(page, width);
        expect(calls).toStrictEqual([]);
      });
      test(`keeps the zoomed page in place at ${width} in ${colorScheme}`, async ({
        page,
        request,
      }) => {
        await addTemplates(request, 'Invoice');
        await servePreview(page);
        const calls: string[] = [];
        page.on('request', (requestEvent) => {
          const url = requestEvent.url();
          if (url.includes('/api/') && !url.endsWith('/api/session')) {
            calls.push(requestEvent.headers()['x-preview-check'] ?? url);
          }
        });
        await Promise.all([
          page.waitForResponse('/api/templates/*/thumbnail'),
          page.goto('/'),
        ]);
        await page.getByRole('link', {name: 'Invoice'}).click();
        await expect(reader(page)).toContainText('First page');
        await expect(button(page, 'Close')).toBeFocused();
        await expect(panel(page)).toBeHidden();
        const fit = await geometry(page);
        await button(page, 'Zoom in').click();
        await expect
          .poll(async () => (await geometry(page)).width)
          .toBeGreaterThan(fit.width);
        await reader(page).evaluate((region) => region.scrollTo(10, 40));
        await checkPosition(page, width);
        await button(page, 'Fingerprint').click();
        await copyAndScroll(page);
        expect(calls).toStrictEqual([
          expect.stringMatching(/\/api\/templates$/u),
          expect.stringMatching(/\/api\/templates\/[^/]+\/thumbnail$/u),
          expect.stringMatching(/\/preview$/u),
          '"current"',
        ]);
        await button(page, 'Use this template').click();
        await expectForm(page, 'Invoice');
      });
    });
  }
}

async function manualCopy(page: Page) {
  await button(page, 'Copy fingerprint').click();
  await expect(panel(page).getByRole('status')).toHaveText(
    'Select the fingerprint to copy it manually.',
  );
  const selection = await panel(page)
    .getByRole('code')
    .evaluate((code) => {
      window.getSelection()?.selectAllChildren(code);
      return window.getSelection()?.toString();
    });
  expect(selection).toBe(hashOf('Offer'));
}

async function tapCard(page: Page) {
  const trigger = page.getByRole('button', {name: /^Fingerprint /u});
  await trigger.tap();
  await manualCopy(page);
  await button(page, 'Hide fingerprint').tap();
  await expect(panel(page)).toBeHidden();
  await expect(trigger).toBeFocused();
}

async function tapPreviewFingerprint(page: Page) {
  await button(page, 'Fingerprint').tap();
  await expect(panel(page).getByRole('code')).toHaveText(hashOf('Offer'));
  await expectTitle(page, 'Offer');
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
    await tapCard(page);
    await page.getByRole('link', {name: 'Offer'}).tap();
    await tapPreviewFingerprint(page);
    attempt.release();
    await expect(button(page, 'Try again')).toBeVisible();
    await expectTitle(page, 'Offer');
    await manualCopy(page);
    await button(page, 'Try again').tap();
    await expect(panel(page)).toBeHidden();
    await tapPreviewFingerprint(page);
    await expect(panel(page).getByRole('status')).toBeEmpty();
    await expect(reader(page)).toContainText('First page');
    await expectTitle(page, 'Offer');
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
    await servePreview(page);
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
  await servePreview(page);
  await page.addInitScript(() => {
    navigator.clipboard.writeText = () =>
      new Promise<void>((resolve) => {
        window.addEventListener('written', () => resolve(), {once: true});
      });
  });
  await page.goto('/');
  await expect(
    page.getByRole('listitem').filter({hasText: /Uploaded .*2020/u}),
  ).toBeVisible();
  await page.getByRole('link', {name: 'Offer'}).click();
  await button(page, 'Fingerprint').click();
  await expect(panel(page).getByRole('code')).toHaveText(hashOf('Offer'));
  await expect(panel(page).getByRole('status')).toBeEmpty();
  await button(page, 'Copy fingerprint').click();
  await button(page, 'Close').click();
  await page.getByRole('link', {name: 'Invoice'}).click();
  await button(page, 'Fingerprint').click();
  await expect(panel(page).getByRole('code')).toHaveText(hashOf('Invoice'));
  await page.evaluate(() => window.dispatchEvent(new Event('written')));
  await expect(panel(page).getByRole('status')).toBeEmpty();
});

test('uses an opaque panel in forced colors and with reduced transparency', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await page.getByRole('button', {name: /^Fingerprint /u}).click();
  const group = panel(page);
  await expect(group).toHaveCSS('backdrop-filter', /blur\(/u);
  const session = await page.context().newCDPSession(page);
  for (const feature of [
    {name: 'forced-colors', value: 'active'},
    {name: 'prefers-reduced-transparency', value: 'reduce'},
  ]) {
    await session.send('Emulation.setEmulatedMedia', {features: [feature]});
    await expect(group).toHaveCSS('backdrop-filter', 'none');
    await expect(group).toHaveCSS('background-color', /^rgb\(/u);
  }
});
