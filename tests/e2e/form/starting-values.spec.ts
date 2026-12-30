/* A template's own values, from the form to the downloaded document. */
import type {Buffer} from 'node:buffer';
import {readFile} from 'node:fs/promises';

import {expect} from '@playwright/test';
import type {APIRequestContext, Page} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addDocument, test} from '../helpers/library';
import {differingDocument, valuedDocument} from '../helpers/starting-template';
import {bodyOf, textOf} from '../helpers/word-file';
import {openPendingPreview} from '../helpers/hold-requests';

async function openTemplate(
  page: Page,
  request: APIRequestContext,
  template: Buffer,
) {
  const id = await addDocument(request, 'Offer', template);
  await page.goto(`/templates/${id}`);
  await expectForm(page, 'Offer');
}

async function download(page: Page): Promise<Buffer> {
  const saving = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  return readFile(await (await saving).path());
}

/** Whether the browser would ask before the page is closed. */
async function asksBeforeLeaving(page: Page): Promise<boolean> {
  return page.evaluate(
    () => !window.dispatchEvent(new Event('beforeunload', {cancelable: true})),
  );
}

async function expectTemplateValues(page: Page) {
  await expect(page.getByRole('textbox', {name: 'Terms'})).toHaveValue(
    'Thirty days.\nNo discount.',
  );
  await expect(page.getByLabel('Signed')).toHaveValue('2026-09-15');
  await expect(page.getByLabel('Founded')).toHaveValue('1850-03-01');
  await expect(page.getByRole('combobox', {name: 'Office'})).toHaveText(
    'Taguig office',
  );
  await expect(page.getByRole('combobox', {name: 'Branch'})).toHaveValue(
    'manila office',
  );
  await expect(page.getByRole('checkbox', {name: 'Insured'})).toBeChecked();
}

test('keeps a template as it is when nothing is changed', async ({
  page,
  request,
}) => {
  const template = valuedDocument();
  await openTemplate(page, request, template);
  await expectTemplateValues(page);
  await expect(page.getByText('No blank fields')).toBeVisible();

  // Passing through the fields changes nothing.
  await page.getByRole('textbox', {name: 'Terms'}).focus();
  for (let step = 0; step < 12; step += 1) {
    await page.keyboard.press('Tab');
  }
  const made = await download(page);

  expect(bodyOf(made)).toBe(bodyOf(template));
  expect(await asksBeforeLeaving(page)).toBe(false);
  await page.getByRole('button', {name: 'Close'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('changes or empties only what the person did, and clears back', async ({
  page,
  request,
}) => {
  await openTemplate(page, request, valuedDocument());
  const terms = page.getByRole('textbox', {name: 'Terms'});

  await terms.fill('Sixty days.');
  await page.getByRole('button', {name: 'Clear Office'}).click();
  await expect(page.getByText('1 blank field')).toBeVisible();
  expect(await asksBeforeLeaving(page)).toBe(true);
  const saving = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await page
    .getByRole('dialog')
    .getByRole('button', {name: 'Download', exact: true})
    .click();
  const changed = textOf(await readFile(await (await saving).path()));
  expect(changed).toContain('Terms: Sixty days.');
  expect(changed).toContain('Office: \n');
  expect(changed).toContain('Founded: 1 March 1850');

  await page.getByRole('button', {name: 'Clear answers'}).click();
  await page.getByRole('button', {name: 'Clear', exact: true}).click();
  await expectTemplateValues(page);
  expect(await asksBeforeLeaving(page)).toBe(false);
});

test('starts differing places and prompts empty, and says so of boxes', async ({
  page,
  request,
}) => {
  await openTemplate(page, request, differingDocument());

  await expect(page.getByRole('textbox', {name: 'Company'})).toHaveValue('');
  await expect(page.getByRole('textbox', {name: 'Notes'})).toHaveValue('');
  const parking = page.getByRole('checkbox', {name: 'Parking'});
  await expect(parking).not.toBeChecked();
  await expect(parking).toHaveAccessibleDescription(
    'Used in 2 places. Ticked in only some places in the template. Your answer applies to all',
  );
  await expect(page.getByText('2 blank fields')).toBeVisible();
});

test.describe(() => {
  test.use({hasTouch: true, viewport: {width: 320, height: 568}});
  test('previews by touch and opens the selected form once with its original values', async ({
    page,
    request,
  }) => {
    const id = await addDocument(request, 'Offer', valuedDocument());
    await page.goto('/');
    const link = page.getByRole('link', {name: 'Offer', exact: true});
    await expect(link).toHaveAttribute('href', `/templates/${id}`);
    const entries = await page.evaluate(() => window.history.length);
    await openPendingPreview(page, () => link.tap());
    await expect(
      page.getByRole('dialog', {name: 'Preview of Offer'}),
    ).toBeVisible();
    await expect(page.getByRole('textbox', {name: 'Terms'})).toHaveCount(0);
    expect(await page.evaluate(() => window.history.length)).toBe(entries);
    await page.getByRole('button', {name: 'Use this template'}).tap();
    await expectForm(page, 'Offer');
    await expect(page).toHaveURL(`/templates/${id}`);
    expect(await page.evaluate(() => window.history.length)).toBe(entries + 1);
    await expectTemplateValues(page);
  });
});
