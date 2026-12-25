/* The form's layout from a phone to a wide screen, and the card that opens it. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {everyKind, expectForm, openForm} from './form-template';
import {addTemplates, test} from './library';
import {causesErrors, errorStatus} from './page-errors';

// The longest labels that a template can give are near 100 characters.
const long =
  'The full legal name of the other party as written on the registration papers they sent in May';
const longChoice =
  'The city of the registered office of the other party as written on the papers sent to us in May';

async function box(locator: Locator) {
  const found = await locator.boundingBox();
  return found ?? {x: 0, y: 0, width: 0, height: 0};
}

async function expectNoSidewaysScroll(page: Page) {
  const widths = await page.evaluate(() => [
    document.documentElement.scrollWidth,
    document.documentElement.clientWidth,
  ]);
  expect(widths[0]).toBe(widths[1]);
}

function downloadButton(page: Page) {
  return page.getByRole('button', {name: 'Download Word file'});
}

for (const colorScheme of ['light', 'dark'] as const) {
  for (const width of [320, 390, 768, 1280, 1440]) {
    // The sheet's padding is narrower below 1024 px.
    const padding = width < 1024 ? 24 : 32;
    test(`fits ${width} px, ${colorScheme}`, async ({page, request}) => {
      await page.setViewportSize({width, height: 800});
      await page.emulateMedia({colorScheme});

      await openForm(page, request, {
        ...everyKind,
        text: [long, 'Averyveryveryveryveryverylongwordwithoutanyspaceatall'],
        combobox: {[longChoice]: [long]},
      });
      await page.getByRole('combobox', {name: longChoice}).fill(long);
      await page.keyboard.press('Tab');

      await expectNoSidewaysScroll(page);
      const sheet = await box(page.getByRole('textbox', {name: long}));
      expect(sheet.width).toBeLessThanOrEqual(720 - 2 * padding);
      expect(Math.abs(sheet.x + sheet.width / 2 - width / 2)).toBeLessThan(2);
      const bar = await box(downloadButton(page));
      expect(bar.y + bar.height).toBeGreaterThan(800 - 40);
    });
  }
}

const link =
  'https://example.com/suppliers/registration/2027/forms/vendor-details?id=1234567890&language=en';

for (const width of [320, 1280]) {
  test(`wraps a line without spaces in its box at ${width} px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 800});
    await openForm(page, request, {text: ['Website', 'Signature']});
    const website = page.getByRole('textbox', {name: 'Website'});

    await website.fill(link.repeat(3));
    await page.getByRole('textbox', {name: 'Signature'}).fill('_'.repeat(200));

    await expectNoSidewaysScroll(page);
    const found = await box(website);
    expect(found.x + found.width).toBeLessThanOrEqual(width);
    // The text takes more lines rather than more width.
    expect(found.height).toBeGreaterThan(32);
  });
}

test('gives Download a row of its own on a phone', async ({page, request}) => {
  await page.setViewportSize({width: 320, height: 640});
  await openForm(page, request);
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');

  const button = await box(downloadButton(page));
  const clear = await box(page.getByRole('button', {name: 'Clear answers'}));

  expect(button.width).toBe(320 - 32);
  expect(clear.y + clear.height).toBeLessThanOrEqual(button.y);
});

/** Tabs through the fields, and checks that the bar covers none of them. */
async function expectNeverCovered(page: Page, names: readonly string[]) {
  const top = await page.getByText(/blank fields$/u).evaluate((count) => {
    let element: Element | null = count;
    while (element && getComputedStyle(element).position !== 'sticky') {
      element = element.parentElement;
    }
    return element?.getBoundingClientRect().top ?? 0;
  });
  for (const name of names) {
    await page.keyboard.press('Tab');
    const field = page.getByRole('textbox', {name, exact: true});
    await expect(field).toBeFocused();
    const found = await box(field);
    expect(found.y + found.height).toBeLessThanOrEqual(top);
  }
}

test('never covers what has focus with the bar', async ({page, request}) => {
  await page.setViewportSize({width: 768, height: 500});
  const names = Array.from({length: 12}, (_value, index) => `Part ${index}`);
  await openForm(page, request, {text: names});

  await expectNeverCovered(page, names);
});

test('lets the bar follow the form in a low window', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 768, height: 400});
  const names = Array.from({length: 12}, (_value, index) => `Part ${index}`);
  await openForm(page, request, {text: names});

  await expect(downloadButton(page)).not.toBeInViewport();
});

test('grows a text box with its text, up to a limit', async ({
  page,
  request,
}) => {
  await openForm(page, request, {text: ['Notes']});
  const notes = page.getByRole('textbox', {name: 'Notes'});
  const {height: oneLine} = await box(notes);
  expect(oneLine).toBeLessThanOrEqual(32);

  await notes.fill('a\nb\nc');
  expect((await box(notes)).height).toBeGreaterThan(oneLine * 1.5);

  await notes.fill('a\n'.repeat(40));
  expect((await box(notes)).height).toBe(240);
});

test('opens from anywhere on a card but its buttons', async ({
  page,
  request,
  context,
}) => {
  await addTemplates(request, 'Invoice');
  await page.goto('/');
  const card = await box(page.getByRole('listitem'));
  await page.getByRole('button', {name: /^Fingerprint /u}).click();
  await page.getByRole('button', {name: 'Close'}).click();
  await page.getByRole('button', {name: 'Delete Invoice'}).click();
  await page.getByRole('button', {name: 'Cancel'}).click();
  expect(new URL(page.url()).hash).toBe('');

  // The name is a real link, so it opens in a new tab too.
  const opening = context.waitForEvent('page');
  await page
    .getByRole('link', {name: 'Invoice'})
    .click({modifiers: ['ControlOrMeta']});
  await expectForm(await opening, 'Invoice');
  expect(new URL(page.url()).hash).toBe('');

  await page.mouse.click(card.x + 20, card.y + 20);
  await expectForm(page, 'Invoice');
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('shows that a template is gone', async ({page}) => {
    await page.goto('/#/templates/00000000-0000-4000-8000-000000000000');
    await expect(
      page.getByRole('heading', {name: 'Template not found'}),
    ).toBeVisible();

    await page.getByRole('link', {name: 'Back to templates'}).click();

    await expect(
      page.getByRole('heading', {name: 'Add your first template'}),
    ).toBeVisible();
  });
});
