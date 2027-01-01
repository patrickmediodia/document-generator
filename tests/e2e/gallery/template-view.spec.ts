/* Checks that changing the template layout preserves the current session. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

async function decorativeIconPaths(control: Locator) {
  return control.evaluate((element) =>
    Array.from(element.querySelectorAll('svg path'), (path) =>
      path.getAttribute('d'),
    ),
  );
}

async function checkView(page: Page, name: string) {
  const view = button(page, `View, ${name}`);
  await view.press('Enter');
  const menu = page.getByRole('menu', {name: 'Template view'});
  await expect(menu.getByRole('menuitemradio')).toHaveText([
    'Gallery',
    'Table',
  ]);
  const selected = menu.getByRole('menuitemradio', {checked: true});
  await expect(selected).toHaveText(name);
  await expect(menu.getByRole('menuitemradio', {checked: false})).toHaveCount(
    1,
  );
  const [icon, chevron] = await decorativeIconPaths(view);
  expect(icon).toBeTruthy();
  expect(chevron).toBeTruthy();
  expect(await decorativeIconPaths(selected)).toContain(icon);
  expect(
    await decorativeIconPaths(
      menu.getByRole('menuitemradio', {checked: false}),
    ),
  ).not.toContain(icon);
  await page.keyboard.press('Escape');
  await expect(view).toBeFocused();
}

async function storage(page: Page) {
  return page.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
}

async function expectFilteredView(page: Page, name: string) {
  await page.getByRole('button', {name: /^View, /u}).press('Space');
  await page.getByRole('menuitemradio', {name}).press('Enter');
  await expect(page.getByRole('menu')).toBeHidden();
  await expect(button(page, `View, ${name}`)).toBeFocused();
  await checkView(page, name);
  await expect(page.getByRole('searchbox')).toHaveValue('Offer');
  await expect(page.getByRole('status')).toHaveText('2 of 3 templates');
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer 2',
    'Offer',
  ]);
}

test('switches locally and starts again in Gallery after reload', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Offer 2', 'Contract');
  await page.goto('/');
  await page.getByRole('searchbox').fill('Offer');
  await checkView(page, 'Gallery');
  const before = await storage(page);
  const address = page.url();
  const pictures = await page
    .getByRole('listitem')
    .getByRole('link')
    .evaluateAll((links) =>
      links
        .map(
          (link) =>
            `${location.origin}/api${link.getAttribute('href') ?? ''}/thumbnail`,
        )
        .sort(),
    );
  const requests: string[] = [];
  page.on('request', (sent) => requests.push(sent.url()));
  for (const name of ['Table', 'Gallery', 'Table']) {
    await expectFilteredView(page, name);
    expect(page.url()).toBe(address);
    expect(await storage(page)).toBe(before);
  }
  expect(requests.sort()).toStrictEqual(pictures);
  await page.reload();
  await checkView(page, 'Gallery');
  await expect(page.getByRole('listitem')).toHaveCount(3);
});
