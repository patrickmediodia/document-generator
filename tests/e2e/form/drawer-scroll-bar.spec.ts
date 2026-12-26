/* The drawer in a computer window, whose scroll bar takes some of the width. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {openForm} from '../helpers/form-template';
import {addTemplates, test} from '../helpers/library';

// Headless Chromium hides scroll bars, as a phone does.
test.use({launchOptions: {ignoreDefaultArgs: ['--hide-scrollbars']}});

test('stays inside a narrow window with a scroll bar', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 600, height: 500});
  // Enough cards to make the gallery behind the drawer scroll.
  await addTemplates(request, 'Invoice', 'Receipt', 'Letter', 'Contract');
  await openForm(page, request, {text: ['Client']});

  const found = await page.getByRole('dialog').boundingBox();

  expect(found?.x).toBe(0);
});

/** Turns the wheel beside the drawer. */
async function turnWheel(page: Page) {
  await page.mouse.move(20, 300);
  await page.mouse.wheel(0, 400);
}

test('holds the gallery still behind a form opened by its address', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 1280, height: 460});
  await addTemplates(request, 'Invoice', 'Receipt', 'Letter', 'Contract');
  await openForm(page, request, {text: ['Client']});
  const title = page.getByRole('heading', {
    name: 'Templates',
    includeHidden: true,
  });
  await expect(
    page.getByRole('link', {name: 'Contract', includeHidden: true}),
  ).toBeVisible();
  const before = await title.boundingBox();

  // The page's own scrolling, which no role stands for.
  // eslint-disable-next-line playwright/no-raw-locators -- only the root element has this style
  const root = page.locator('html');

  await expect(root).toHaveCSS('overflow-y', 'hidden');
  await page.getByRole('button', {name: 'Close'}).click();
  await expect(page.getByRole('dialog')).toBeHidden();

  await expect(root).toHaveCSS('overflow-y', 'visible');
  expect((await title.boundingBox())?.x).toBe(before?.x);
  await turnWheel(page);
  await expect
    .poll(() => page.evaluate(() => window.scrollY))
    .toBeGreaterThan(0);
});
