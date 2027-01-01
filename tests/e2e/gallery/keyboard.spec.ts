/* Checks tab order, focus indicators and keyboard actions in the library. */
import {expect} from '@playwright/test';
import type {APIRequestContext, Locator, Page} from '@playwright/test';

import {wordUpload} from '../helpers/files';
import {addTemplates, test} from '../helpers/library';
import {libraryMessage} from '../helpers/library-message';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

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

function cardLink(page: Page, name: string) {
  return page.getByRole('link', {name, exact: true});
}

function fingerprint(page: Page, name: string) {
  return page.getByRole('button', {
    name: new RegExp(`^Fingerprint [0-9a-f]{8} of ${name}$`, 'u'),
  });
}

async function openTwo(page: Page, request: APIRequestContext) {
  await addTemplates(request, 'Offer', 'Invoice');
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Offer'})).toBeVisible();
}

/** Tabs through the gallery. Every stop must look focused. */
async function expectEveryStop(page: Page, request: APIRequestContext) {
  await openTwo(page, request);
  const search = page.getByRole('searchbox');

  await expectNextStop(page, search);
  await expectNextStop(page, button(page, 'Upload'));
  await expectNextStop(page, button(page, 'View, Gallery'));
  await expectNextStop(page, button(page, 'More'));
  for (const name of ['Invoice', 'Offer']) {
    await expectNextStop(page, cardLink(page, name));
    await expectNextStop(page, fingerprint(page, name));
    await expectNextStop(page, button(page, 'Copy fingerprint'));
    await expectNextStop(page, button(page, 'Hide fingerprint'));
    await expectNextStop(page, button(page, `Delete ${name}`));
  }

  await search.focus();
  await page.keyboard.type('inv');
  await expectNextStop(page, button(page, 'Clear search'));
  await page.keyboard.press('Enter');
  await expect(search).toBeFocused();
  await expect(search).toHaveValue('');
}

test('reaches every control in the order it appears', async ({
  page,
  request,
}) => {
  await expectEveryStop(page, request);
});

test('shows where focus is in forced colors', async ({page, request}) => {
  await page.emulateMedia({forcedColors: 'active'});
  await expectEveryStop(page, request);
});

test('clears a search without matches and dismisses a message', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  await page.getByRole('searchbox').fill('zz');
  await page.getByText('Clear search').press('Enter');
  await expect(page.getByRole('searchbox')).toBeFocused();

  const chooser = page.waitForEvent('filechooser');
  await button(page, 'Upload').press('Enter');
  await (
    await chooser
  ).setFiles(wordUpload('Notes.docx', '{{a}}', '{{b', '{{c', '{{d', '{{e'));
  await button(page, 'Show all 4 items').press('Enter');
  await expect(libraryMessage(page)).toBeFocused();
  await button(page, 'Dismiss').press('Enter');
  await expect(button(page, 'Upload')).toBeFocused();
});

/** Has a file refused at once, then picks another from the message. */
async function chooseAfterRefusal(page: Page) {
  await page.getByLabel('Word file').setInputFiles({
    ...wordUpload('old.docx'),
    name: 'old.doc',
  });
  await button(page, 'Dismiss').focus();
  const second = page.waitForEvent('filechooser');
  await button(page, 'Choose another file').press('Enter');
  await page.unroute('/api/templates?*');
  await (await second).setFiles(wordUpload('Notes.docx'));
}

test.describe(() => {
  test.use(causesErrors(errorStatus(503), noAnswer));

  test('keeps focus through failed uploads', async ({page}) => {
    let attempts = 0;
    await page.route('/api/templates?*', (route) => {
      attempts += 1;
      return route.fulfill({
        status: 503,
        json: {code: 'server_busy', message: `Busy on attempt ${attempts}.`},
      });
    });
    await page.goto('/');
    const chooser = page.waitForEvent('filechooser');
    await button(page, 'Upload').press('Enter');
    await (await chooser).setFiles(wordUpload('Notes.docx'));

    await button(page, 'Try again').press('Enter');
    await expect(page.getByRole('heading', {level: 1})).toBeFocused();
    await expect(page.getByText('Busy on attempt 2.')).toBeVisible();

    await page.unroute('/api/templates?*');
    await page.route('/api/templates?*', (route) => route.abort());
    await button(page, 'Try again').press('Enter');
    await expect(
      page.getByText("Couldn't confirm the upload of Notes.docx."),
    ).toBeVisible();
    await button(page, 'Try again').press('Enter');
    await expect(page.getByRole('heading', {level: 1})).toBeFocused();
    await expect(button(page, 'Try again')).toBeVisible();

    await expect(button(page, 'Upload')).toBeEnabled();
    await chooseAfterRefusal(page);
    await expect(
      page.getByText('Notes uploaded.', {exact: true}),
    ).toBeVisible();
    await expect(button(page, 'Upload')).toBeFocused();
  });
});

for (const width of [320, 1280]) {
  test(`tabs through Table and returns to the right name at ${width}px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 720});
    await openTwo(page, request);
    await page.getByRole('searchbox').fill('o');
    await button(page, 'View, Gallery').press('Enter');
    await page.keyboard.press('ArrowDown');
    await expect(
      page.getByRole('menuitemradio', {name: 'Table'}),
    ).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(button(page, 'View, Table')).toBeFocused();
    await expectNextStop(page, button(page, 'More'));
    await expectNextStop(page, cardLink(page, 'Invoice'));
    await page.keyboard.press('Enter');
    await expect(
      page.getByRole('heading', {level: 1, name: 'Invoice'}),
    ).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('table')).toBeVisible();
    await expect(cardLink(page, 'Invoice')).toBeFocused();
    await expect(page.getByRole('searchbox')).toHaveValue('o');
    await expectNextStop(page, fingerprint(page, 'Invoice'));
    await expectNextStop(page, button(page, 'Delete Invoice'));
    await expectNextStop(page, cardLink(page, 'Offer'));
  });
}

async function expectViewKeys(page: Page) {
  const view = button(page, 'View, Gallery');
  await page.keyboard.press('Space');
  const gallery = page.getByRole('menuitemradio', {name: 'Gallery'});
  await expect(gallery).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(page.getByRole('menuitemradio', {name: 'Table'})).toBeFocused();
  await page.keyboard.press('ArrowUp');
  await expect(gallery).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(view).toBeFocused();
  await expect(page.getByRole('menu')).toBeHidden();
  await page.keyboard.press('Enter');
  await expect(gallery).toBeFocused();
}

for (const width of [320, 1280]) {
  test(`dismisses toolbar menus and tabs onward at ${width}px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 568});
    await openTwo(page, request);
    const view = button(page, 'View, Gallery');
    const more = button(page, 'More');
    await expectNextStop(page, page.getByRole('searchbox'));
    await expectNextStop(page, button(page, 'Upload'));
    await expectNextStop(page, view);
    await expectViewKeys(page);
    await expectNextStop(page, more);
    await expect(page.getByRole('menu')).toBeHidden();
    await page.keyboard.press('Space');
    const bin = page.getByRole('menuitem', {name: 'Recycle bin'});
    await expect(bin).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(more).toBeFocused();
    await expect(bin).toBeHidden();
    await page.keyboard.press('Enter');
    await expect(bin).toBeFocused();
    await expectNextStop(page, cardLink(page, 'Invoice'));
    await expect(bin).toBeHidden();
  });
}
