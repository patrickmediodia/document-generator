/* Slips that a person makes in a form, as a real browser takes them. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {openForm} from '../helpers/form-template';
import {test} from '../helpers/library';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

/** Types into the date's month, day and year, then leaves the field. */
async function typeDate(page: Page, keys: string) {
  await openForm(page, page.request, {date: ['Start date'], text: ['Client']});
  await page.getByLabel('Start date').focus();
  await page.keyboard.type(keys);
  await page.getByRole('textbox', {name: 'Client'}).focus();
}

test('asks for all four digits of a year', async ({page}) => {
  await typeDate(page, '010526');

  await expect(page.getByText('Enter the year with four digits')).toBeVisible();
});

test('calls a date that does not exist unreal', async ({page}) => {
  await typeDate(page, '02302026');

  await expect(page.getByText('Enter a real date, or clear it')).toBeVisible();
});

for (const name of ['Download Word file', 'Clear answers']) {
  test(`keeps the dialog of "${name}" through a double click`, async ({
    page,
    request,
  }) => {
    await openForm(page, request, {text: ['Client', 'Total']});
    await page.getByRole('textbox', {name: 'Client'}).fill('Ada');

    await button(page, name).dblclick({delay: 100});

    // The second click lands outside the dialog that the first one opened.
    // Its title is a question, which the drawer's is not.
    const dialog = page.getByRole('dialog', {name: /\?$/u});
    await expect(dialog).toBeVisible();
    await page.mouse.click(5, 5);
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  });
}
