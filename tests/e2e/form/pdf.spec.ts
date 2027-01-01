/* "Download PDF", with a stand-in in the converter's place. */
import {readFile} from 'node:fs/promises';

import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {expectNoViolations} from '../helpers/axe';
import {test} from '../helpers/converter';
import {download, openForm} from '../helpers/form-template';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

const unavailable =
  "PDFs can't be made just now. The Word download still works.";
const failed =
  "This document can't be made into a PDF here. Download the Word file and save it as a PDF in Word.";
const busy = 'Many documents are being made just now. Try again in a minute.';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

/** Opens a form of one filled field, so that nothing is asked first. */
async function openFilledForm(
  page: Page,
  request: Parameters<typeof openForm>[1],
) {
  await openForm(page, request, {text: ['Client']});
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');
}

async function colorOf(locator: Locator) {
  return locator.evaluate((element) => getComputedStyle(element).color);
}

/** Notes each document that the page asks for and each file that it saves. */
function watch(page: Page) {
  const seen = {requests: 0, saved: 0};
  page.on('request', (sent) => {
    seen.requests += sent.url().endsWith('/documents') ? 1 : 0;
  });
  page.on('download', () => {
    seen.saved += 1;
  });
  return seen;
}

test.describe(() => {
  test.use(causesErrors(errorStatus(503)));

  test('says that PDFs cannot be made without a converter', async ({
    page,
    request,
  }) => {
    await openFilledForm(page, request);

    await button(page, 'Download PDF').click();

    await expect(page.getByText(unavailable)).toBeVisible();
    await expectNoViolations(page);
    expect((await download(page)).name).toBe('Offer.docx');
  });

  test('says that many documents are being made', async ({page, request}) => {
    await openFilledForm(page, request);
    await page.route('**/documents', (route) =>
      route.fulfill({status: 503, json: {code: 'server_busy', message: busy}}),
    );

    await button(page, 'Download PDF').click();

    await expect(page.getByText(busy)).toBeVisible();
    await expect(button(page, 'Try again')).toBeVisible();
  });
});

test.describe(() => {
  test.use(causesErrors(errorStatus(422)));

  test('says that a document cannot be made into a PDF', async ({
    page,
    request,
    startConverter,
  }) => {
    await startConverter('fail');
    await openFilledForm(page, request);

    await button(page, 'Download PDF').click();

    await expect(page.getByText(failed)).toBeVisible();
    await expectNoViolations(page);
  });
});

test.describe(() => {
  test.use(causesErrors(noAnswer));

  test('says that the app did not respond when the connection is lost', async ({
    page,
    request,
  }) => {
    await openFilledForm(page, request);
    await page.route('**/documents', (route) => route.abort('failed'));

    await button(page, 'Download PDF').click();

    await expect(
      page.getByText("The app didn't respond. Your answers are still here."),
    ).toBeVisible();
  });
});

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(colorScheme, () => {
    test.use({colorScheme, contextOptions: {reducedMotion: 'reduce'}});

    test('downloads a PDF by keyboard', async ({
      page,
      request,
      startConverter,
    }) => {
      const said = await recordAnnouncements(page);
      await startConverter('convert');
      await openFilledForm(page, request);
      await button(page, 'Clear answers').focus();
      await page.keyboard.press('Tab');
      await expect(button(page, 'Download PDF')).toBeFocused();

      const saving = page.waitForEvent('download');
      await page.keyboard.press('Enter');
      const saved = await saving;

      expect(saved.suggestedFilename()).toBe('Offer.pdf');
      const bytes = await readFile(await saved.path(), 'latin1');
      expect(bytes.startsWith('%PDF-')).toBe(true);
      await expect(
        page.getByText('Lines and pages can differ slightly from Word.'),
      ).toBeVisible();
      await expect.poll(() => said).toContain('Preparing…');
      await expect
        .poll(() => said.join('\n'))
        .toContain('Offer.pdf downloaded.');
      await expect(button(page, 'Download PDF')).toBeFocused();
      await expectNoViolations(page);
    });
  });
}

test('makes one PDF for a double click', async ({
  page,
  request,
  startConverter,
}) => {
  await startConverter('convert');
  await openFilledForm(page, request);
  const seen = watch(page);

  // The PDF arrives between the two clicks, so only their count tells.
  await button(page, 'Download PDF').click();
  await expect(page.getByText('Offer.pdf downloaded.')).toBeVisible();
  await button(page, 'Download PDF').click({clickCount: 2});
  await expect(page.getByText('Offer.pdf downloaded.')).toBeVisible();

  await expect.poll(() => seen).toStrictEqual({requests: 2, saved: 2});
});

for (const {name, file, format} of [
  {name: 'Download PDF', file: 'Offer.pdf', format: 'pdf'},
  {name: 'Download Word file', file: 'Offer.docx', format: 'word'},
]) {
  test(`makes one document for a held Enter on ${name}`, async ({
    page,
    request,
    startConverter,
  }) => {
    await startConverter('convert');
    await openFilledForm(page, request);
    const seen = watch(page);
    const sent = page.waitForRequest('**/documents');
    await button(page, name).focus();

    await page.keyboard.down('Enter');
    await expect(page.getByText(`${file} downloaded.`)).toBeVisible();
    // A key that is down already repeats.
    await page.keyboard.down('Enter');
    await page.keyboard.down('Enter');
    await page.keyboard.up('Enter');
    await expect(button(page, name)).toBeEnabled();

    await expect.poll(() => seen).toStrictEqual({requests: 1, saved: 1});
    expect((await sent).postDataJSON()).toStrictEqual({
      format,
      answers: {'name:client': 'Ada'},
    });
  });
}

test('waits for a PDF, and gives it up when the drawer closes', async ({
  page,
  request,
  startConverter,
}) => {
  await openFilledForm(page, request);
  const converter = await startConverter('hold');
  const seen = watch(page);

  await button(page, 'Download PDF').dblclick();

  await converter.says('received');
  await expect(button(page, 'Preparing…')).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await expect(button(page, 'Download Word file')).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await expectNoViolations(page);
  // The label is the only word on the wait, so it is as dark as other text.
  const usual = await colorOf(page.getByRole('heading', {name: 'Offer'}));
  await expect(button(page, 'Preparing…')).toHaveCSS('color', usual);
  await expect(button(page, 'Download Word file')).not.toHaveCSS(
    'color',
    usual,
  );
  await expect(
    button(page, 'Preparing…').getByRole('progressbar', {includeHidden: true}),
  ).toBeVisible();

  await button(page, 'Close').click();
  await expect(
    page.getByText('Your document is still being made. Closing stops it'),
  ).toBeVisible();
  await button(page, 'Discard answers').click();

  await converter.says('stopped');
  expect(seen).toStrictEqual({requests: 1, saved: 0});
});

/** How wide each download button is, whatever it says. */
async function downloadWidths(page: Page) {
  const buttons = page.getByRole('button', {name: /Download|Preparing/u});
  await expect(buttons).toHaveCount(2);
  return buttons.evaluateAll((elements) =>
    elements.map((element) => element.getBoundingClientRect().width),
  );
}

for (const name of ['Download PDF', 'Download Word file']) {
  test(`keeps the width of the buttons while ${name} prepares`, async ({
    page,
    request,
  }) => {
    await openFilledForm(page, request);
    const before = await downloadWidths(page);
    // Never answered, so the page stays as it is while it waits.
    await page.route('**/documents', () => undefined);

    await button(page, name).click();

    await expect(button(page, 'Preparing…')).toBeVisible();
    expect(await downloadWidths(page)).toStrictEqual(before);
  });
}

// As long as a German label can be, with a word that does not break.
const longLabel =
  'Ausgefülltes Dokument als Portabledokumentformatdatei herunterladen';

test('holds both buttons at 320 px, also with long labels', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 320, height: 640});
  await openFilledForm(page, request);

  for (const name of ['Download PDF', 'Download Word file']) {
    const named = button(page, name);
    await named.evaluate((element, label) => {
      const text = element.lastChild;
      if (text) {
        text.textContent = label;
      }
    }, longLabel);
  }

  const buttons = button(page, longLabel);
  await expect(buttons).toHaveCount(2);
  // How far each label reaches past its button, and each button past the window.
  const overhangs = await buttons.evaluateAll((elements) =>
    elements.map((element) => {
      const {left, right} = element.getBoundingClientRect();
      const label = element.scrollWidth - element.clientWidth;
      return Math.max(0, label, -left, right - window.innerWidth);
    }),
  );
  expect(overhangs).toStrictEqual([0, 0]);
});
