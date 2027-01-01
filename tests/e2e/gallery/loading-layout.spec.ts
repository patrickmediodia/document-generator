/* Checks the loading indicators during a slow library request. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {expectNoViolations} from '../helpers/axe';
import {holdRequests} from '../helpers/hold-requests';
import {test} from '../helpers/library';
import {holdStill} from '../helpers/motion';
import {chooseView} from '../helpers/toolbar';

async function animations(page: Page) {
  return page
    .getByRole('progressbar', {includeHidden: true})
    .evaluate((group) =>
      group.getAnimations({subtree: true}).map((wave) => {
        const timing = wave.effect?.getTiming();
        return [timing?.duration, timing?.iterations];
      }),
    );
}

async function centerOf(target: Locator) {
  return target.evaluate((element) => {
    const {x, y, width, height} = element.getBoundingClientRect();
    return [Math.round(x + width / 2), Math.round(y + height / 2)] as const;
  });
}

const message = 'Loading templates…';

async function resultsCenter(page: Page) {
  return page.getByRole('main').evaluate((main) => {
    const toolbar = main.querySelector('h1')?.parentElement;
    if (!toolbar) {
      throw new Error('Missing template toolbar');
    }
    const style = getComputedStyle(main);
    const {x, width, bottom} = main.getBoundingClientRect();
    const top =
      toolbar.getBoundingClientRect().bottom + parseFloat(style.rowGap);
    const end = bottom - parseFloat(style.paddingBottom);
    return [Math.round(x + width / 2), Math.round((top + end) / 2)] as const;
  });
}

async function openWaitingGallery(page: Page) {
  const start = new Date('2026-01-01T00:00:00Z');
  await page.clock.install({time: start});
  await page.clock.pauseAt(new Date(start.getTime() + 60_000));
  await page.goto('/');
  const view = page.getByRole('button', {name: 'View, Gallery'});
  const label = page.getByText(message);
  await expect(label).toBeVisible();
  const center = await resultsCenter(page);
  expect(await centerOf(label)).toStrictEqual(center);
  await page.keyboard.press('Tab');
  await expect(view).toBeFocused();
  return {view, center};
}

async function expectSlowGallery(
  page: Page,
  center: readonly [number, number],
  width: number,
) {
  const spinner = page.getByRole('progressbar', {name: message});
  await expect(spinner).toBeVisible();
  await expect(
    page.getByRole('progressbar', {includeHidden: true}),
  ).toHaveCount(1);
  expect(await centerOf(spinner)).toStrictEqual(center);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    width,
  );
  expect(await animations(page)).not.toStrictEqual([]);
  const label = spinner.getByText(message);
  await expect(label).toBeVisible();
  const [x, y] = await centerOf(label);
  expect(x).toBe(center[0]);
  expect(y).toBeGreaterThan(center[1]);
}

for (const colorScheme of ['light', 'dark'] as const) {
  for (const [width, height] of [
    [320, 568],
    [1280, 800],
  ] as const) {
    test(`centers one spinner at ${width}px in ${colorScheme}`, async ({
      page,
    }) => {
      await page.setViewportSize({width, height});
      await page.emulateMedia({colorScheme});
      const release = await holdRequests(page, '/api/templates');
      const {view, center} = await openWaitingGallery(page);
      await page.clock.fastForward(1000);
      await page.clock.resume();
      await expectSlowGallery(page, center, width);
      await expect(view).toBeFocused();
      await page.emulateMedia({reducedMotion: 'reduce'});
      await expect.poll(async () => animations(page)).toStrictEqual([]);
      await expect(page.getByText(message)).toBeVisible();
      await expectNoViolations(page);
      release();
      await expect(page.getByText('Add your first template')).toBeVisible();
      await expect(view).toBeFocused();
    });
  }
}

test('announces once across switches and waves once on rows', async ({
  page,
}) => {
  const priorities: string[] = [];
  await recordAnnouncements(page, (text, priority) => {
    if (text === message) {
      priorities.push(priority);
    }
  });
  const release = await holdRequests(page, '/api/templates');
  await holdStill(page);
  await page.goto('/');
  await expect(page.getByRole('progressbar', {name: message})).toBeVisible();
  await chooseView(page, 'Table');
  await expect(page.getByRole('progressbar')).toHaveCount(0);
  expect(await animations(page)).toStrictEqual(
    Array.from({length: 20}, () => [3000, 1]),
  );
  await page.emulateMedia({reducedMotion: 'reduce'});
  await expect.poll(async () => animations(page)).toStrictEqual([]);
  await chooseView(page, 'Gallery');
  await expect(page.getByRole('progressbar', {name: message})).toBeVisible();
  expect(await animations(page)).toStrictEqual([]);
  release();
  await expect(page.getByText('Add your first template')).toBeVisible();
  expect(priorities).toStrictEqual(['normal']);
  await expect(
    page.getByRole('progressbar', {includeHidden: true}),
  ).toHaveCount(0);
});
