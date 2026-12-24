import {createHash} from 'node:crypto';

import {expect, test} from '@playwright/test';
import type {Page, Route} from '@playwright/test';

async function expectConnected(page: Page, navigate: () => Promise<unknown>) {
  const [response] = await Promise.all([
    page.waitForResponse('/api/health'),
    navigate(),
  ]);
  expect(response.request().method()).toBe('GET');
  expect(response.status()).toBe(200);
  const data: unknown = await response.json();
  expect(data).toStrictEqual({status: 'ok'});
  await expect(
    page.getByRole('heading', {name: 'Documents Generator'}),
  ).toBeVisible();
  const status = page.getByRole('status');
  await expect(status).toHaveText('API connected.');
  await expect(status).toBeVisible();
}

for (const viewport of [
  {width: 1280, height: 800},
  {width: 390, height: 844},
]) {
  test(`connects through Vite at ${viewport.width}x${viewport.height}`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await expectConnected(page, () => page.goto('/'));
  });
}

const seed = process.env.BROWSER_SEED ?? '42';

// Derive independent values per scenario so reordering tests preserves replay.
for (const fault of ['network', 'server', 'payload']) {
  const values = createHash('sha256').update(`${seed}:${fault}`).digest();
  const width = 320 + (values.readUInt16BE(0) % 1121);
  const height = 480 + (values.readUInt16BE(2) % 601);
  async function fail(route: Route) {
    if (fault === 'network') {
      return route.abort();
    }
    if (fault === 'server') {
      return route.fulfill({
        status: 500 + (values.readUInt8(4) % 100),
        json: {status: 'ok'},
      });
    }
    return route.fulfill({json: {status: values.readUInt8(4)}});
  }

  test(`recovers from ${fault} failure at ${width}x${height} (seed ${seed})`, async ({
    page,
  }) => {
    await page.setViewportSize({width, height});
    await page.route('/api/health', fail);
    await page.goto('/');
    const status = page.getByRole('status');
    await expect(status).toHaveText(
      'API unavailable. Start the backend and reload this page.',
    );
    await expect(status).toBeVisible();

    await page.unroute('/api/health', fail);
    await expectConnected(page, () => page.reload());
  });
}
