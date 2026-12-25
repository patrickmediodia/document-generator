/*
 * A combo box keeps typed text unless an option is chosen. A text that differs
 * from an option only in capitals takes the option's spelling on leaving.
 */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {cities, openForm} from './form-template';
import {test} from './library';

const leavings = {
  Tab: async (page: Page) => page.keyboard.press('Tab'),
  Escape: async (page: Page) => page.keyboard.press('Escape'),
  'a click elsewhere': async (page: Page) =>
    page.getByRole('heading', {level: 1}).click(),
};

function cityBox(page: Page) {
  return page.getByRole('combobox', {name: 'City'});
}

async function typeCity(
  page: Page,
  request: Parameters<typeof openForm>[1],
  typed: string,
) {
  await openForm(page, request, {
    combobox: {City: cities},
    text: ['Client'],
  });
  await cityBox(page).click();
  await cityBox(page).pressSequentially(typed);
}

for (const typed of ['Lon', 'Xyz']) {
  for (const [name, leave] of Object.entries(leavings)) {
    test(`keeps "${typed}" after ${name}`, async ({page, request}) => {
      await typeCity(page, request, typed);

      await leave(page);
      await page.getByRole('textbox', {name: 'Client'}).click();

      await expect(cityBox(page)).toHaveValue(typed);
    });
  }
}

test('takes the highlighted option on Enter after "Lon"', async ({
  page,
  request,
}) => {
  await typeCity(page, request, 'Lon');
  await expect(page.getByRole('option')).toHaveText(['London']);

  await page.keyboard.press('Enter');

  await expect(cityBox(page)).toHaveValue('London');
});

test('keeps "Xyz" on Enter, with no empty list', async ({page, request}) => {
  await typeCity(page, request, 'Xyz');
  await expect(page.getByRole('listbox')).toBeHidden();

  await page.keyboard.press('Enter');

  await expect(cityBox(page)).toHaveValue('Xyz');
});

test('takes a clicked option, and can be emptied', async ({page, request}) => {
  await typeCity(page, request, 'P');
  await page.getByRole('option', {name: 'Paris'}).click();
  await expect(cityBox(page)).toHaveValue('Paris');
  await expect(cityBox(page)).toBeFocused();

  await cityBox(page).fill('');

  await page.keyboard.press('Tab');
  await expect(cityBox(page)).toHaveValue('');
});
