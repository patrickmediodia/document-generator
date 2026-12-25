/* The form by keyboard: order, focus, dialogs and what is announced. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {download, openForm} from './form-template';
import {test} from './library';

/** Tabs to the next control, which must be this one and must look focused. */
async function expectNextStop(page: Page, control: Locator) {
  const before = await control.screenshot({animations: 'disabled'});
  await page.keyboard.press('Tab');
  await expect(control).toBeFocused();
  const after = await control.screenshot({animations: 'disabled'});
  expect(after.equals(before)).toBe(false);
}

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

async function fillByKeyboard(page: Page) {
  await expectNextStop(page, page.getByRole('textbox', {name: 'Client'}));
  await page.keyboard.type('Ada');
  await expectNextStop(page, page.getByRole('textbox', {name: 'Address'}));
  await page.keyboard.type('1 Example Street');
  await page.keyboard.press('Enter');
  await page.keyboard.type('Leeds');

  // The date's three parts and its calendar button.
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Start date')).toBeFocused();
  const office = page.getByRole('combobox', {name: 'Office'});
  for (let part = 0; part < 4; part += 1) {
    await page.keyboard.press('Tab');
  }
  await expect(office).toBeFocused();
  await page.keyboard.press('Enter');
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await expect(office).toHaveText('Taguig');
  await expectNextStop(page, button(page, 'Clear Office'));
  await expectNextStop(page, page.getByRole('combobox', {name: 'City'}));
}

/** Downloads with two blank fields: the date and the city. */
async function expectDownloadByKeyboard(page: Page) {
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', {
    name: 'Download with 2 blank fields?',
  });
  await expect(button(page, 'Keep editing')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(button(page, 'Download Word file')).toBeFocused();

  // Keep editing goes to the first blank field.
  await page.keyboard.press('Enter');
  await expect(button(page, 'Keep editing')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Start date')).toBeFocused();

  await button(page, 'Download Word file').focus();
  await page.keyboard.press('Enter');
  await expect(button(page, 'Keep editing')).toBeFocused();
  const saved = await download(page, async () => {
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
  });
  expect(saved.text).toContain('Office: Taguig');
}

async function expectClearByKeyboard(page: Page) {
  await button(page, 'Clear answers').focus();
  await page.keyboard.press('Enter');
  await expect(button(page, 'Cancel')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(button(page, 'Clear answers')).toBeFocused();

  await page.keyboard.press('Enter');
  await expect(button(page, 'Cancel')).toBeFocused();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  const client = page.getByRole('textbox', {name: 'Client'});
  await expect(client).toBeFocused();
  await expect(client).toHaveValue('');
}

test('fills in and downloads a form without a mouse', async ({
  page,
  request,
}) => {
  await openForm(page, request);
  await page.keyboard.press('Shift+Tab');
  await expect(page.getByRole('link', {name: 'Templates'})).toBeFocused();
  await page.getByRole('heading', {level: 1}).focus();

  await fillByKeyboard(page);
  await page.keyboard.press('Tab');
  await expectNextStop(page, page.getByRole('checkbox', {name: 'Remote'}));
  await page.keyboard.press('Space');
  await expectNextStop(page, button(page, 'Clear answers'));
  await expectNextStop(page, button(page, 'Download Word file'));

  await expectDownloadByKeyboard(page);
  await expectClearByKeyboard(page);
});

test('takes focus to an unfinished date, and sends nothing', async ({
  page,
  request,
}) => {
  await openForm(page, request, {date: ['Start date'], text: ['Client']});
  const date = page.getByLabel('Start date');
  await date.focus();
  await page.keyboard.type('1');

  await button(page, 'Download Word file').click();

  await expect(page.getByText('Check 1 field.')).toBeVisible();
  await expect(date).toBeFocused();
  await expect(
    page.getByText('Enter a complete date, or clear it'),
  ).toBeVisible();

  await date.fill('2027-01-04');
  await expect(
    page.getByText('Enter a complete date, or clear it'),
  ).toBeHidden();
});

test('announces errors, progress and results without moving focus', async ({
  page,
  request,
}) => {
  const said: string[] = [];
  await page.exposeFunction('recordAnnouncement', (message: string) =>
    said.push(message),
  );
  await page.addInitScript(() => {
    Object.assign(document, {
      ariaNotify: (message: string) => {
        const record: unknown = Reflect.get(window, 'recordAnnouncement');
        if (typeof record === 'function') {
          Reflect.apply(record, window, [message]);
        }
      },
    });
  });
  await openForm(page, request, {text: ['Client']});
  const client = page.getByRole('textbox', {name: 'Client'});
  await client.fill('a'.repeat(10_001));
  await expect(page.getByRole('alert')).toHaveText(
    'Use 10,000 characters or fewer',
  );
  await expect(client).toBeFocused();

  await client.fill('Ada');
  await download(page);

  await expect.poll(() => said).toContain('Preparing…');
  await expect.poll(() => said.join('\n')).toContain('Offer.docx downloaded.');
  await expect(button(page, 'Download Word file')).toBeFocused();
});
