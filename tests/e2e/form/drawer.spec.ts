/* The drawer that holds a form: how it opens, closes and fits the window. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm, openForm} from '../helpers/form-template';
import {addTemplates, test} from '../helpers/library';
import {waitForMotion} from '../helpers/motion';
import {causesErrors, errorStatus} from '../helpers/page-errors';
import {openPendingPreview} from '../helpers/hold-requests';

function drawer(page: Page) {
  return page.getByRole('dialog');
}

function card(page: Page, name: string) {
  return page.getByRole('link', {name, exact: true});
}

async function expectGallery(page: Page) {
  await expect(drawer(page)).toBeHidden();
  await expect(page.getByRole('heading', {name: 'Templates'})).toBeVisible();
  expect(new URL(page.url()).pathname).toBe('/');
}

/** Opens the gallery with another page before it, then a form from its card. */
async function openFromCard(page: Page) {
  await addTemplates(page.request, 'Invoice');
  await page.goto('about:blank');
  await page.goto('/');
  await openPendingPreview(page, () => card(page, 'Invoice').click());
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expectForm(page, 'Invoice');
}

const ways = [
  {
    way: 'two clicks on Close',
    close: async (page: Page) => {
      await page.getByRole('button', {name: 'Close'}).dblclick({delay: 20});
    },
  },
  {
    way: 'two clicks beside the drawer',
    close: async (page: Page) => {
      await page.mouse.dblclick(20, 300, {delay: 20});
    },
  },
  {
    way: 'Escape twice',
    close: async (page: Page) => {
      await page.keyboard.press('Escape');
      await page.keyboard.press('Escape');
    },
  },
];

for (const {way, close} of ways) {
  test(`goes back one step on ${way}`, async ({page}) => {
    await openFromCard(page);

    await close(page);

    await expectGallery(page);
    await expect(card(page, 'Invoice')).toBeFocused();
    // The form's entry is still ahead, so only one step was taken.
    await page.goForward();
    await expectForm(page, 'Invoice');
    await page.goBack();
    await expectGallery(page);
  });
}

test('stays open through a double click on a card', async ({page}) => {
  await addTemplates(page.request, 'Invoice', 'Offer');
  await page.goto('/');

  await openPendingPreview(page, () =>
    card(page, 'Offer').dblclick({delay: 100}),
  );
  await expect(
    page.getByRole('dialog', {name: 'Preview of Offer'}),
  ).toBeVisible();
  await page
    .getByRole('button', {name: 'Use this template'})
    .dblclick({delay: 100});

  await expectForm(page, 'Offer');
  // A drawer that took the second click as a close has slid away by now.
  await waitForMotion(page);
  await expect(page).toHaveURL(/\/templates\//u);
  await expectForm(page, 'Offer');
});

test('replaces the address of a form that was opened directly', async ({
  page,
}) => {
  await openForm(page, page.request, {text: ['Client']});
  const entries = await page.evaluate(() => window.history.length);
  await page.reload();
  await expectForm(page, 'Offer');

  await page.getByRole('button', {name: 'Close'}).click();

  await expectGallery(page);
  await expect(card(page, 'Offer')).toBeFocused();
  expect(await page.evaluate(() => window.history.length)).toBe(entries);
});

test('goes back after a reload of a form opened from its card', async ({
  page,
}) => {
  await openFromCard(page);
  await page.reload();
  await expectForm(page, 'Invoice');

  await page.getByRole('button', {name: 'Close'}).click();
  await expectGallery(page);

  await page.goForward();
  await expectForm(page, 'Invoice');
});

test('focuses the name when Forward overtakes the closing', async ({page}) => {
  await openFromCard(page);
  await page.getByRole('button', {name: 'Close'}).click();
  await page.waitForURL((url) => url.pathname === '/');

  await page.goForward();

  await expectForm(page, 'Invoice');
});

test('focuses the title while a later form loads', async ({page}) => {
  await openFromCard(page);
  await page.getByRole('button', {name: 'Close'}).click();
  await expectGallery(page);
  // The template never arrives. The form's code has been loaded by now.
  await page.route('/api/templates/*', () => undefined);

  await openPendingPreview(page, () => card(page, 'Invoice').click());
  await page.getByRole('button', {name: 'Use this template'}).click();

  await expect(
    page.getByRole('heading', {name: 'Template', exact: true}),
  ).toBeFocused();
});

test('returns focus to the card when the list is back at once', async ({
  page,
}) => {
  await openFromCard(page);
  const listed = await (await page.request.get('/api/templates')).text();
  await page.route('/api/templates', (route) =>
    route.fulfill({contentType: 'application/json', body: listed}),
  );

  await page.getByRole('button', {name: 'Close'}).click();

  await expect(card(page, 'Invoice')).toBeFocused();
});

/** Escape takes an open list away, and leaves the drawer. */
async function expectListClosesFirst(page: Page, name: string) {
  const field = page.getByRole('combobox', {name});
  await field.click();
  await expect(page.getByRole('listbox')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('listbox')).toBeHidden();
  await expect(field).toBeVisible();
}

test('closes one layer at a time on Escape', async ({page}) => {
  await openForm(page, page.request);
  await expectListClosesFirst(page, 'Office');
  await expectListClosesFirst(page, 'City');

  await page.getByRole('button', {name: 'Download Word file'}).click();
  const question = page.getByRole('dialog', {name: /blank fields/u});
  await expect(question).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(question).toBeHidden();
  await expect(page.getByRole('combobox', {name: 'City'})).toBeVisible();
  // Until focus is back in the drawer, nothing there hears a key.
  await expect(
    page.getByRole('button', {name: 'Download Word file'}),
  ).toBeFocused();

  await page.keyboard.press('Escape');
  await expectGallery(page);
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('closes on Escape when the template is gone', async ({page}) => {
    await page.goto('/templates/00000000-0000-4000-8000-000000000000');
    await expect(
      page.getByRole('heading', {name: 'This template was deleted for good'}),
    ).toBeFocused();

    await page.keyboard.press('Escape');

    await expectGallery(page);
  });
});

for (const {window, width} of [
  {window: 1280, width: 640},
  {window: 768, width: 640},
  {window: 390, width: 390},
  {window: 320, width: 320},
]) {
  test(`is ${width} px wide in a window of ${window} px`, async ({page}) => {
    await page.setViewportSize({width: window, height: 800});
    await openForm(page, page.request, {text: ['Client']});

    await expect
      .poll(() => drawer(page).boundingBox())
      .toStrictEqual({x: window - width, y: 0, width, height: 800});
  });
}
