import {createHash} from 'node:crypto';

import {expect} from '@playwright/test';
import type {Route} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

const seed = process.env.BROWSER_SEED ?? '42';

// Derive independent values per scenario so reordering tests preserves replay.
for (const fault of ['network', 'server', 'payload'] as const) {
  const values = createHash('sha256').update(`${seed}:${fault}`).digest();
  const width = 320 + (values.readUInt16BE(0) % 1121);
  const height = 480 + (values.readUInt16BE(2) % 601);
  const status = 500 + (values.readUInt8(4) % 100);
  const expectedErrors = {
    network: [noAnswer],
    server: [errorStatus(status)],
    payload: [],
  }[fault];
  async function fail(route: Route) {
    if (fault === 'network') {
      return route.abort();
    }
    if (fault === 'server') {
      return route.fulfill({status});
    }
    return route.fulfill({json: {templates: values.readUInt8(4)}});
  }

  test.describe(() => {
    test.use(causesErrors(...expectedErrors));

    test(`recovers from ${fault} failure at ${width}x${height} (seed ${seed})`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'Invoice');
      await page.setViewportSize({width, height});
      await page.route('/api/templates', fail);
      await page.goto('/');
      await expect(page.getByRole('alert')).toContainText(
        "Couldn't load your templates",
      );

      await page.unroute('/api/templates', fail);
      await page.getByRole('button', {name: 'Try again'}).click();

      await expect(page.getByRole('heading', {name: 'Invoice'})).toBeVisible();
      await expect(page.getByRole('heading', {level: 1})).toBeFocused();
    });
  });
}
