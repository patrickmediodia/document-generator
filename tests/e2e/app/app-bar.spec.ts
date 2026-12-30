/* Checks how the app bar fits beside the signed-in account. */
import {expect} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {test} from '../helpers/page-errors';

test('keeps the title and a short account name on one line at 320px', async ({
  page,
}) => {
  await page.setViewportSize({width: 320, height: 568});
  const person = {
    name: 'Demo',
    account_tag: 'a'.repeat(64),
    is_administrator: false,
  };
  await page.route('/api/session', (route) =>
    route.fulfill({json: {sign_in: true, person}}),
  );
  await page.route('/api/templates', (route) =>
    route.fulfill({json: {templates: []}}),
  );
  await page.goto('/');
  const bar = page.getByRole('banner');
  await expect(bar.getByRole('button', {name: 'Sign out'})).toBeInViewport({
    ratio: 1,
  });
  for (const text of [app.appName, person.name]) {
    const label = bar.getByText(text, {exact: true});
    const lines = await label.evaluate((element) => {
      const range = document.createRange();
      range.selectNodeContents(element);
      return range.getClientRects().length;
    });
    expect(lines, text).toBe(1);
    expect(
      await label.evaluate(
        (element) => element.scrollWidth <= element.clientWidth,
      ),
      text,
    ).toBe(true);
  }
});
