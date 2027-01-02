/* Checks the placement and announcement of session waits and refusals. */
import {expect} from '@playwright/test';
import type {Page, Route} from '@playwright/test';
import app from '../../../frontend/src/app-name.json' with {type: 'json'};

import {recordAnnouncements} from '../helpers/announced';
import {errorStatus, test} from '../helpers/page-errors';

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
    await checkWait(page, `Opening ${app.appName}…`, polite);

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

test.describe('a refused first check', () => {
  test.use({expectedErrors: [errorStatus(403)]});

  test('keeps its words off the edges of a narrow screen', async ({page}) => {
    await page.setViewportSize({width: 320, height: 568});
    const reason =
      'The app accepts this page only at its own address, so open it there and check the address again.';
    await page.route('/api/session', (route) =>
      route.fulfill({
        status: 403,
        json: {code: 'request_not_allowed', message: reason},
      }),
    );
    await page.goto('/');
    const words = page.getByText(reason);
    await expect(words).toBeVisible();
    await expect(page).toHaveTitle(`Couldn’t open ${app.appName}`);
    const space = await words.evaluate((element) => {
      const range = document.createRange();
      range.selectNodeContents(element);
      const text = range.getBoundingClientRect();
      return Math.min(text.left, innerWidth - text.right);
    });
    expect(space).toBeGreaterThanOrEqual(16);
  });
});
