import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {addTemplates, test} from './library';

// 250 characters and ".docx" make the longest file name the API takes.
const longName = 'Supercalifragilistic_agreement_'.repeat(9).slice(0, 250);
// colorNeutralBackground2 in webLightTheme and webDarkTheme.
const backgrounds = {
  light: 'rgb(250, 250, 250)',
  dark: 'rgb(31, 31, 31)',
} as const;

/** Nothing scrolls sideways, and every heading shows all of its text. */
async function expectNothingClipped(page: Page) {
  const overflow = await page.evaluate(() => {
    const root = document.documentElement;
    return root.scrollWidth - root.clientWidth;
  });
  // An open dialog locks scrolling, which can leave this below zero.
  expect(overflow).toBeLessThanOrEqual(0);
  const clipped = await page.getByRole('heading').evaluateAll((headings) =>
    headings.flatMap((heading) => {
      // The heading and everything around it, up to the page.
      const boxes = [heading];
      for (let box = heading.parentElement; box; box = box.parentElement) {
        boxes.push(box);
      }
      const {right} = heading.getBoundingClientRect();
      const isCut =
        right > document.documentElement.clientWidth ||
        boxes.some(
          (box) =>
            box !== document.documentElement &&
            box !== document.body &&
            getComputedStyle(box).overflow !== 'visible' &&
            (box.scrollWidth > box.clientWidth ||
              box.scrollHeight > box.clientHeight),
        ) ||
        heading.scrollWidth > heading.clientWidth + 1;
      return isCut ? [heading.textContent] : [];
    }),
  );
  expect(clipped).toStrictEqual([]);
}

const sizes = [
  {width: 320, columns: 1},
  {width: 390, columns: 1},
  {width: 768, columns: 2},
  {width: 1280, columns: 4},
  {width: 1440, columns: 5},
];

for (const colorScheme of ['light', 'dark'] as const) {
  for (const {width, columns} of sizes) {
    test(`lays out at ${width}px in ${colorScheme}`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'A', 'B', 'C', 'D', 'E', longName);
      await page.setViewportSize({width, height: 800});
      await page.emulateMedia({colorScheme});
      await page.goto('/');

      await expect(page.getByRole('heading', {name: longName})).toBeVisible();
      await expect(page.getByRole('main')).toHaveCSS('max-width', '1344px');
      const lefts = await page
        .getByRole('listitem')
        .evaluateAll((items) =>
          items.map((item) => item.getBoundingClientRect().left),
        );
      expect(new Set(lefts).size).toBe(columns);
      await expectNothingClipped(page);

      await page.getByRole('button', {name: `Delete ${longName}`}).click();
      await expect(page.getByRole('alertdialog')).toBeVisible();
      await expectNothingClipped(page);
      await page.getByRole('button', {name: 'Cancel'}).click();
      await page.getByRole('searchbox').fill(longName.repeat(2));
      await expect(page.getByRole('heading', {level: 2})).toContainText(
        'No templates match',
      );
      await expectNothingClipped(page);
    });
  }

  test(`follows the system color preference to ${colorScheme}`, async ({
    page,
  }) => {
    await page.emulateMedia({
      colorScheme: colorScheme === 'light' ? 'dark' : 'light',
    });
    await page.goto('/');
    await expect(page.getByRole('heading', {level: 1})).toBeVisible();

    await page.emulateMedia({colorScheme});

    await expect
      .poll(() =>
        page
          .getByRole('main')
          .evaluate(
            (main) =>
              getComputedStyle(main.parentElement ?? main).backgroundColor,
          ),
      )
      .toBe(backgrounds[colorScheme]);
  });
}
