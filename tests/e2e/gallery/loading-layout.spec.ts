/* Checks the decorative placeholders during a slow library request. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {holdRequests} from '../helpers/hold-requests';
import {test} from '../helpers/library';
import {holdStill} from '../helpers/motion';
import {chooseView} from '../helpers/toolbar';

async function waves(page: Page) {
  return page
    .getByRole('progressbar', {includeHidden: true})
    .evaluate((group) =>
      group.getAnimations({subtree: true}).map((wave) => {
        const timing = wave.effect?.getTiming();
        return [timing?.duration, timing?.iterations];
      }),
    );
}

test('waves once on cards and rows and stops for reduced motion', async ({
  page,
}) => {
  const release = await holdRequests(page, '/api/templates');
  await holdStill(page);
  await page.goto('/');
  await expect(page.getByText('Loading templates…')).toBeVisible();
  expect(await waves(page)).toStrictEqual(
    Array.from({length: 12}, () => [3000, 1]),
  );
  await expect(page.getByRole('progressbar')).toHaveCount(0);
  await chooseView(page, 'Table');
  expect(await waves(page)).toStrictEqual(
    Array.from({length: 20}, () => [3000, 1]),
  );
  await page.emulateMedia({reducedMotion: 'reduce'});
  await expect.poll(async () => waves(page)).toStrictEqual([]);
  await chooseView(page, 'Gallery');
  expect(await waves(page)).toStrictEqual([]);
  release();
  await expect(page.getByText('Add your first template')).toBeVisible();
  await expect(
    page.getByRole('progressbar', {includeHidden: true}),
  ).toHaveCount(0);
});
