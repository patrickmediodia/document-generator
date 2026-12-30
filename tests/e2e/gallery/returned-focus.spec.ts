/* Where focus is once a form is closed: on the card that was opened. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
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
    await page.keyboard.press('Enter');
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
  await button(page, 'Close').click();
  await expect(fingerprint(page, 'Invoice')).toBeFocused();

  await cardLink(page, 'Offer').click();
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
