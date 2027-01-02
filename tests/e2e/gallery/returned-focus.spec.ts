/* Where focus is once a form is closed: on the card that was opened. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {holdRequests, openPendingPreview} from '../helpers/hold-requests';
import {addTemplates, test} from '../helpers/library';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function cardLink(page: Page, name: string) {
  return page.getByRole('link', {name, exact: true});
}

function fingerprint(page: Page, name: string) {
  return page.getByRole('button', {
    name: new RegExp(`^Fingerprint [0-9a-f]{8} of ${name}$`, 'u'),
  });
}

/** Tabs from the top, past other cards' buttons, to a card's link. */
async function tabTo(page: Page, name: string) {
  const link = cardLink(page, name);
  await expect(link).toBeVisible();
  await expect(async () => {
    await page.keyboard.press('Tab');
    await expect(link).toBeFocused({timeout: 100});
  }).toPass({timeout: 10_000, intervals: [50]});
}

const ways = {
  Escape: async (page: Page) => page.keyboard.press('Escape'),
  Close: async (page: Page) => button(page, 'Close').press('Enter'),
  Back: async (page: Page) => page.goBack(),
  'a click beside': async (page: Page) => page.mouse.click(20, 300),
  'Discard answers': async (page: Page) => {
    await page.getByRole('textbox', {name: 'client'}).fill('Ada');
    await page.keyboard.press('Escape');
    await button(page, 'Discard answers').press('Enter');
  },
};

test.beforeEach(async ({page, request}) => {
  await addTemplates(request, 'Report', 'Offer', 'Invoice');
  await page.goto('/');
});

for (const [way, close] of Object.entries(ways)) {
  test(`returns to the opened card after ${way}`, async ({page}) => {
    await tabTo(page, 'Offer');
    await openPendingPreview(page, () => page.keyboard.press('Enter'));
    await button(page, 'Use this template').press('Enter');
    await expectForm(page, 'Offer');

    await close(page);

    await expect(page.getByRole('dialog')).toBeHidden();
    await expect(cardLink(page, 'Offer')).toBeFocused();
  });
}

test('returns to the card after a fingerprint was looked at', async ({
  page,
}) => {
  await fingerprint(page, 'Invoice').click();
  await button(page, 'Hide fingerprint').click();
  await expect(fingerprint(page, 'Invoice')).toBeFocused();

  await openPendingPreview(page, () => cardLink(page, 'Offer').click());
  await page.getByRole('button', {name: 'Use this template'}).press('Enter');
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');

  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(cardLink(page, 'Offer')).toBeFocused();
});

test('returns to the card of a form that came from the address', async ({
  page,
}) => {
  await tabTo(page, 'Report');
  const address = await cardLink(page, 'Offer').getAttribute('href');
  expect(address).toMatch(/^\/templates\//u);

  await page.goto(address ?? '/');
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');

  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(cardLink(page, 'Offer')).toBeFocused();
});

const previewExits = {
  Close: ways.Close,
  Escape: ways.Escape,
  'a click beside': async (page: Page) => page.mouse.click(2, 240),
};

for (const [exit, close] of Object.entries(previewExits)) {
  test(`leaves the preview via ${exit} and restores the search and scroll`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width: 320, height: 480});
    await addTemplates(request, 'Order', 'Quote');
    await page.reload();
    await page.getByRole('searchbox').fill('o');
    const link = cardLink(page, 'Report');
    await link.scrollIntoViewIfNeeded();
    const top = await page.evaluate(() => window.scrollY);
    expect(top).toBeGreaterThan(0);
    await openPendingPreview(page, () => link.press('Enter'));
    await expect(
      page.getByRole('dialog', {name: 'Preview of Report', exact: true}),
    ).toBeVisible();
    await expect(button(page, 'Close')).toBeFocused();
    await expect(page).toHaveURL('/');
    await close(page);
    await expect(link).toBeFocused();
    await expect(page.getByRole('searchbox')).toHaveValue('o');
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(top);
  });
}

test('focuses the gallery heading when a pending deletion removes the previewed card', async ({
  page,
}) => {
  const release = await holdRequests(page, '/api/templates/*');
  await button(page, 'Delete Offer').click();
  await openPendingPreview(page, () => cardLink(page, 'Offer').click());
  await expect(
    page.getByRole('dialog', {name: 'Preview of Offer'}),
  ).toBeVisible();
  release();
  await expect(
    page.getByRole('link', {name: 'Offer', includeHidden: true}),
  ).toHaveCount(0);
  await button(page, 'Close').click();
  await expect(
    page.getByRole('heading', {level: 1, name: 'Templates'}),
  ).toBeFocused();
});

test('focuses the gallery heading when a search hides the returned card', async ({
  page,
}) => {
  await openPendingPreview(page, () => cardLink(page, 'Offer').click());
  await button(page, 'Use this template').press('Enter');
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');
  await expect(cardLink(page, 'Offer')).toBeFocused();
  await page.getByRole('searchbox').fill('Report');

  await page.goForward();
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');

  await expect(page.getByRole('heading', {name: 'Templates'})).toBeFocused();
});
