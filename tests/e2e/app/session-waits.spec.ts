/* Checks the placement and announcement of pending session messages. */
import {expect} from '@playwright/test';
import type {Page, Route} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {test} from '../helpers/page-errors';

async function checkWait(page: Page, message: string, polite: string[]) {
  const wait = page.getByText(message, {exact: true});
  await expect(wait).toBeVisible();
  await expect(page.getByRole('main')).toBeHidden();
  await expect.poll(() => polite.join(' ')).toContain(message);
  const top = await page
    .getByRole('banner')
    .evaluate((bar) => bar.getBoundingClientRect().bottom);
  const offsets = await wait.evaluate((element, barBottom) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const text = range.getBoundingClientRect();
    return {
      x: Math.abs(text.left + text.width / 2 - innerWidth / 2),
      y: Math.abs(text.top + text.height / 2 - (innerHeight + barBottom) / 2),
      overflow:
        document.documentElement.scrollWidth > innerWidth ||
        document.documentElement.scrollHeight > innerHeight,
    };
  }, top);
  expect.soft(offsets.x, message).toBeLessThanOrEqual(1);
  expect.soft(offsets.y, message).toBeLessThanOrEqual(1);
  expect(offsets.overflow).toBe(false);
}

for (const viewport of [
  {width: 320, height: 568},
  {width: 1280, height: 720},
]) {
  test(`centers session waits below the bar at ${viewport.width}px`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    const polite: string[] = [];
    await recordAnnouncements(page, (message, priority) => {
      if (priority === 'normal') {
        polite.push(message);
      }
    });
    let holdSession: (route: Route) => void;
    const session = new Promise<Route>((resolve) => {
      holdSession = resolve;
    });
    await page.route('/api/session', (route) => holdSession(route));
    await page.route('/api/templates', (route) =>
      route.fulfill({json: {templates: []}}),
    );
    await page.goto('/');
    const request = await session;
    await checkWait(page, 'Checking your sign-in…', polite);

    const person = {
      name: 'Sam',
      account_tag: 'a'.repeat(64),
      is_administrator: false,
    };
    await request.fulfill({json: {sign_in: true, person}});
    await page.route('/api/session/logout', () => undefined);
    await expect(page.getByRole('main')).toBeVisible();
    await page.getByRole('button', {name: 'Sign out'}).press('Enter');
    const logout = page.waitForRequest('/api/session/logout');
    await page
      .getByRole('dialog')
      .getByRole('button', {name: 'Sign out'})
      .press('Enter');
    await logout;
    await checkWait(page, 'Signing out…', polite);
  });
}
