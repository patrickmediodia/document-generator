/* Checks the card for choosing a sign-in, as the built page draws it. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};

import {expectNoViolations} from '../helpers/axe';
import {test} from '../helpers/library';

const webLightBrandBackground2 = 'rgb(235, 243, 252)';
const mockUpNavy = 'rgb(19, 35, 59)';
const backgrounds = {light: webLightBrandBackground2, dark: mockUpNavy};

function microsoft(page: Page) {
  return page.getByRole('link', {name: 'Sign in with Microsoft'});
}

function local(page: Page) {
  return page.getByRole('link', {name: `Use a ${app.appName} account`});
}

async function openCard(page: Page) {
  await page.route('/api/session', (route) =>
    route.fulfill({
      json: {sign_in: true, person: null, sign_in_chooser: true},
    }),
  );
  await page.goto('/sign-in');
  await expect(microsoft(page)).toBeVisible();
}

async function cardBox(page: Page) {
  return page.getByRole('main').evaluate((main) => {
    const box = main.firstElementChild?.getBoundingClientRect();
    return {left: box?.left, width: box?.width};
  });
}

async function shownMarkSymbolAndIllustration(page: Page) {
  return page
    .getByRole('main')
    .evaluate((main) =>
      Array.from(
        main.querySelectorAll('img'),
        (picture) => picture.checkVisibility() && picture.naturalWidth > 0,
      ),
    );
}

async function scrollsSideways(page: Page) {
  return page.evaluate(
    () =>
      document.documentElement.scrollWidth >
      document.documentElement.clientWidth,
  );
}

async function pageBackground(page: Page) {
  return page.getByRole('main').evaluate((main) => {
    const painted = main.parentElement ?? main;
    return getComputedStyle(painted).backgroundColor;
  });
}

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(colorScheme, () => {
    test.use({colorScheme});

    test('paints the card page and passes the scan', async ({page}) => {
      await openCard(page);

      expect(await pageBackground(page)).toBe(backgrounds[colorScheme]);
      await expectNoViolations(page);
    });
  });
}

const layouts = [
  {width: 1280, card: 448, illustration: true},
  {width: 901, card: 378.5, illustration: true},
  {width: 900, card: 448, illustration: false},
  {width: 390, card: 358, illustration: false},
  {width: 320, card: 288, illustration: false},
];

for (const {width, card, illustration} of layouts) {
  test(`fits the card into ${width} pixels`, async ({page}) => {
    await page.setViewportSize({width, height: 800});
    await openCard(page);

    expect((await cardBox(page)).width).toBe(card);
    await expect
      .poll(() => shownMarkSymbolAndIllustration(page))
      .toStrictEqual([true, true, illustration]);
    expect(await scrollsSideways(page)).toBe(false);
  });
}

test('reaches both actions in order with the keyboard', async ({page}) => {
  await page.route('/api/session/login?*', (route) =>
    route.fulfill({contentType: 'text/html', body: 'Provider'}),
  );
  await openCard(page);

  await page.keyboard.press('Tab');
  await expect(microsoft(page)).toBeFocused();
  await expect(microsoft(page)).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('Tab');
  await expect(local(page)).toBeFocused();
  await page.keyboard.press('Enter');

  await expect(page).toHaveURL('/api/session/login?method=local');
  expect(page.context().pages()).toHaveLength(1);
});

test('keeps both actions without artwork and custom styles', async ({page}) => {
  await page.route('**/*.svg', (route) =>
    route.fulfill({contentType: 'image/svg+xml', body: '<svg/>'}),
  );
  await page.route('/api/session/login?*', (route) =>
    route.fulfill({contentType: 'text/html', body: 'Provider'}),
  );
  await openCard(page);
  await page.evaluate(() => {
    for (const sheet of document.styleSheets) {
      sheet.disabled = true;
    }
  });

  await expect(page.getByRole('heading', {level: 1})).toHaveText(app.appName);
  await expect(local(page)).toBeVisible();
  await microsoft(page).click();

  await expect(page).toHaveURL('/api/session/login?method=microsoft');
});
