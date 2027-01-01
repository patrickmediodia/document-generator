/* Checks how the app bar greets the signed-in account and fits beside it. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {test} from '../helpers/page-errors';

async function openAs(page: Page, name: string, width: number) {
  await page.setViewportSize({width, height: 568});
  const person = {
    name,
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
  return bar;
}

/** The greeting, shown or not, around the name. */
function greetingOf(bar: Locator, name: string) {
  return bar.getByText(`Hi, ${name}`, {exact: true});
}

/** How many lines the text takes, and whether any of it is cut off. */
async function fit(label: Locator) {
  return label.evaluate((element) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const tops = [...range.getClientRects()].map((rect) => rect.top);
    return {
      lines: new Set(tops.map(Math.round)).size,
      cut: element.scrollWidth > element.clientWidth,
    };
  });
}

test('greets the person by name', async ({page}) => {
  const bar = await openAs(page, 'Demo', 1280);

  await expect(greetingOf(bar, 'Demo')).toHaveText('Hi, Demo', {
    useInnerText: true,
  });
});

test('keeps the title and a short name alone on one line at 320px', async ({
  page,
}) => {
  const bar = await openAs(page, 'Demo', 320);
  const greeting = greetingOf(bar, 'Demo');

  await expect(greeting).toHaveText('Demo', {useInnerText: true});
  for (const label of [bar.getByText(app.appName, {exact: true}), greeting]) {
    expect(await fit(label)).toStrictEqual({lines: 1, cut: false});
  }
});

for (const name of ['Demo '.repeat(40).trim(), 'שלום '.repeat(40).trim()]) {
  test(`cuts off ${name.slice(0, 4)}, a long name, on one line`, async ({
    page,
  }) => {
    const bar = await openAs(page, name, 1280);

    expect(await fit(greetingOf(bar, name))).toMatchObject({cut: true});
    expect((await bar.boundingBox())?.height).toBeLessThan(80);
  });
}
