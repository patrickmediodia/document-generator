/* Checks that changing the template layout preserves the current session. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

async function storage(page: Page) {
  return page.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
}

test('switches locally and starts again in Gallery after reload', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Offer 2', 'Contract');
  await page.goto('/');
  await page.getByRole('searchbox').fill('Offer');
  const before = await storage(page);
  const address = page.url();
  const requests: string[] = [];
  page.on('request', (sent) => requests.push(sent.url()));
  for (const name of ['Table', 'Gallery', 'Table']) {
    await button(page, name).press('Enter');
    await expect(button(page, name)).toBeFocused();
    await expect(page.getByRole('button', {pressed: true})).toHaveText(name);
    await expect(page.getByRole('searchbox')).toHaveValue('Offer');
    await expect(page.getByRole('status')).toHaveText('2 of 3 templates');
    await expect(page.getByRole('heading', {level: 2})).toHaveText([
      'Offer 2',
      'Offer',
    ]);
    expect(page.url()).toBe(address);
    expect(await storage(page)).toBe(before);
  }
  expect(requests).toStrictEqual([]);
  await page.reload();
  await expect(button(page, 'Gallery')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('listitem')).toHaveCount(3);
});
