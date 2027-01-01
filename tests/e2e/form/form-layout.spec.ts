/* The form's layout from a phone to a wide screen, and the card that opens it. */
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {
  download,
  everyKind,
  expectForm,
  openForm,
} from '../helpers/form-template';
import {addDocument, addTemplates, test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';
import {formDocument} from '../helpers/word-file';
import {openPendingPreview} from '../helpers/hold-requests';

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
    const drawerWidth = Math.min(640, width);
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
      const field = await box(page.getByRole('textbox', {name: long}));
      expect(field.x).toBeGreaterThanOrEqual(width - drawerWidth + 24);
      expect(field.x + field.width).toBeLessThanOrEqual(width - 24);
      // The footer is at the window's bottom.
      const bar = await box(downloadButton(page));
      expect(bar.y + bar.height).toBeGreaterThan(800 - 40);
    });
  }
}

test('keeps the count at the start and Download at the end', async ({
  page,
  request,
}) => {
  // Nothing is typed, so no Clear answers button stands between them.
  await openForm(page, request, {text: ['Client']});

  const drawer = await box(page.getByRole('dialog'));
  const count = await box(page.getByText('1 blank field'));
  const button = await box(downloadButton(page));

  // The footer's padding, and the line at the drawer's left side.
  expect(count.x - drawer.x).toBe(24 + 1);
  expect(drawer.x + drawer.width - (button.x + button.width)).toBe(24);
});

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

test('keeps the fields from scrolling sideways under a pasted word', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 1280, height: 800});
  await openForm(page, request, {
    text: ['Client'],
    combobox: {City: ['Leeds']},
  });
  const word = 'w'.repeat(120);
  const client = page.getByRole('textbox', {name: 'Client'});
  const city = page.getByRole('combobox', {name: 'City'});

  await client.fill(word);
  await city.fill(word);
  await page.keyboard.press('Tab');

  const sideways = await client.evaluate((field) =>
    [...(field.closest('[role="dialog"]')?.querySelectorAll('*') ?? [])]
      .filter((part) => !part.matches('input, textarea'))
      .filter((part) => part.scrollWidth > part.clientWidth)
      .filter((part) => getComputedStyle(part).overflowX !== 'visible')
      .map((part) => part.className),
  );
  expect(sideways).toStrictEqual([]);
  const drawer = await box(page.getByRole('dialog'));
  for (const field of [client, city]) {
    const found = await box(field);
    expect(found.x + found.width).toBeLessThanOrEqual(drawer.x + drawer.width);
  }
});

test('gives each Download a row of its own on a phone', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 320, height: 640});
  await openForm(page, request);
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');

  const button = await box(downloadButton(page));
  const pdf = await box(page.getByRole('button', {name: 'Download PDF'}));
  const clear = await box(page.getByRole('button', {name: 'Clear answers'}));

  // The footer's padding, and the line at the drawer's left side.
  expect(button.width).toBe(320 - 48 - 1);
  expect(pdf.width).toBe(button.width);
  expect(clear.y + clear.height).toBeLessThanOrEqual(pdf.y);
  expect(pdf.y + pdf.height).toBeLessThanOrEqual(button.y);
});

/** Tabs through the fields, and checks that the footer covers none of them. */
async function expectNeverCovered(page: Page, names: readonly string[]) {
  // Past the Close button.
  await page.keyboard.press('Tab');
  for (const name of names) {
    await page.keyboard.press('Tab');
    const field = page.getByRole('textbox', {name, exact: true});
    await expect(field).toBeFocused();
    await expect(field).toBeInViewport({ratio: 1});
    const found = await box(field);
    const top = await page
      .getByText(/blank fields$/u)
      .evaluate(
        (count) => count.closest('footer')?.getBoundingClientRect().top ?? 0,
      );
    expect(found.y + found.height).toBeLessThanOrEqual(top);
  }
}

test('never covers what has focus with the footer', async ({page, request}) => {
  await page.setViewportSize({width: 768, height: 500});
  const names = Array.from({length: 12}, (_value, index) => `Part ${index}`);
  await openForm(page, request, {text: names});

  await expectNeverCovered(page, names);
});

test('scrolls the whole drawer in a low window', async ({page, request}) => {
  await page.setViewportSize({width: 768, height: 400});
  const names = Array.from({length: 12}, (_value, index) => `Part ${index}`);
  await openForm(page, request, {text: names});

  await expect(downloadButton(page)).not.toBeInViewport();
  await downloadButton(page).scrollIntoViewIfNeeded();
  await expect(page.getByRole('heading', {level: 1})).not.toBeInViewport();
});

test('shows the whole of a field reached by Tab in a very low window', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 320, height: 200});
  const names = Array.from({length: 6}, (_value, index) => `Part ${index}`);
  await openForm(page, request, {text: names});

  // Past the Close button.
  await page.keyboard.press('Tab');
  for (const name of names) {
    await page.keyboard.press('Tab');
    const field = page.getByRole('textbox', {name, exact: true});
    await expect(field).toBeFocused();
    await expect(field).toBeInViewport({ratio: 1});
  }
});

test('keeps the fields in reach under a long name and a message', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 320, height: 520});
  const name = 'Agreement '.repeat(12).trim();
  const id = await addDocument(request, name, formDocument({text: ['Client']}));
  await page.goto(`/templates/${id}`);
  await expectForm(page, name);
  const client = page.getByRole('textbox', {name: 'Client'});
  await client.fill('Ada');
  await download(page);
  await expect(
    page.getByRole('dialog').getByText('Downloaded', {exact: false}),
  ).toBeVisible();

  await client.focus();
  await expect(client).toBeInViewport({ratio: 1});
  // The wheel over the name scrolls the drawer, down to its end.
  await page.getByRole('heading', {level: 1}).hover();
  await page.mouse.wheel(0, 1000);
  await expect(downloadButton(page)).toBeInViewport({ratio: 1});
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
  await page.getByRole('button', {name: 'Hide fingerprint'}).click();
  expect(new URL(page.url()).pathname).toBe('/');

  // The name is a real link, so it opens in a new tab too.
  const cardLink = page.getByRole('link', {name: 'Invoice'});
  await expect(cardLink).toHaveAttribute('aria-haspopup', 'dialog');
  for (const click of [
    () => cardLink.click({modifiers: ['ControlOrMeta']}),
    () => cardLink.click({button: 'middle'}),
  ]) {
    const opening = context.waitForEvent('page');
    await click();
    const other = await opening;
    await expectForm(other, 'Invoice');
    await other.close();
    await expect(page).toHaveURL('/');
    await expect(page.getByRole('dialog')).toBeHidden();
  }

  await openPendingPreview(page, () =>
    page.mouse.click(card.x + card.width / 2, card.y + 20),
  );
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expectForm(page, 'Invoice');
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('shows that a template is gone', async ({page}) => {
    await page.goto('/templates/00000000-0000-4000-8000-000000000000');
    await expect(
      page.getByRole('heading', {name: 'This template was deleted for good'}),
    ).toBeVisible();

    await page.getByRole('link', {name: 'Back to templates'}).click();

    await expect(
      page.getByRole('heading', {name: 'Add your first template'}),
    ).toBeVisible();
  });
});
