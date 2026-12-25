import {expect} from '@playwright/test';
import type {Dialog, Page} from '@playwright/test';

import {chooseFile, draggedFile, wordUpload} from './files';
import {download, everyKind, expectForm} from './form-template';
import {test} from './library';
import {formDocument} from './word-file';

/** Collects every host the page asks. */
function watchHosts(page: Page) {
  const hosts = new Set<string>();
  page.on('request', (request) => hosts.add(new URL(request.url()).host));
  return hosts;
}

async function expectBothUploaded(page: Page) {
  await chooseFile(
    page,
    wordUpload('Invoice.docx', '{{client}}', '{{total}}', '{{a', '{{b'),
  );
  await expect(
    page.getByText('Invoice uploaded, with 2 items to check.', {exact: true}),
  ).toBeVisible();
  await expect(page.getByText('2 fields found.', {exact: true})).toBeVisible();

  await page.locator('body').dispatchEvent('drop', {
    dataTransfer: await draggedFile(page, 'Offer letter.docx'),
  });
  await expect(
    page.getByText('Offer letter uploaded.', {exact: true}),
  ).toBeVisible();
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer letter',
    'Invoice',
  ]);
}

test('uploads, searches, survives a reload and deletes', async ({
  page,
  baseURL,
}) => {
  const hosts = watchHosts(page);
  await page.goto('/');
  await expect(
    page.getByRole('heading', {name: 'Add your first template'}),
  ).toBeVisible();
  await expectBothUploaded(page);

  await page.getByRole('searchbox', {name: 'Search templates'}).fill('INV');
  await expect(page.getByRole('status')).toHaveText('1 of 2 templates');
  await page.reload();
  await expect(page.getByRole('status')).toHaveText('2 templates');

  await page.getByRole('button', {name: 'Delete Invoice'}).click();
  await page.getByRole('button', {name: 'Delete', exact: true}).click();
  await expect(page.getByText('Invoice deleted.', {exact: true})).toBeVisible();
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer letter',
  ]);

  // eslint-disable-next-line playwright/no-networkidle -- Only a quiet network shows that no late request leaves the host.
  await page.waitForLoadState('networkidle');
  expect([...hosts]).toStrictEqual([new URL(baseURL ?? '').host]);
});

/** Fills every kind of field as a person would. */
async function fillIn(page: Page) {
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada Lovelace');
  await page
    .getByRole('textbox', {name: 'Address'})
    .fill('1 Example Street\nLeeds');
  await page.getByLabel('Start date').fill('2027-01-04');
  await page.getByRole('combobox', {name: 'Office'}).click();
  await page.getByRole('option', {name: 'Taguig'}).click();
  await page.getByRole('combobox', {name: 'City'}).fill('Bristol');
  await page.getByRole('checkbox', {name: 'Remote'}).check();
}

async function expectAnswers(page: Page) {
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(
    'Ada Lovelace',
  );
  await expect(page.getByRole('combobox', {name: 'City'})).toHaveValue(
    'Bristol',
  );
  await expect(page.getByRole('checkbox', {name: 'Remote'})).toBeChecked();
}

/** Reloads, and says whether the browser asked first. */
async function reloadAsking(page: Page) {
  let asked = false;
  function accept(dialog: Dialog) {
    asked = dialog.type() === 'beforeunload';
    void dialog.accept();
  }
  // Taken off again: a reload that does not ask would leave it listening.
  page.on('dialog', accept);
  await page.reload();
  page.off('dialog', accept);
  return asked;
}

/** Uploads the template with every kind of field, and opens its card. */
async function uploadAndOpen(page: Page) {
  await page.goto('/');
  await chooseFile(page, {
    name: 'Offer.docx',
    mimeType: '',
    buffer: formDocument(everyKind),
  });
  await page.getByRole('link', {name: 'Offer', exact: true}).click();
  await expectForm(page, 'Offer');
  await expect(page).toHaveTitle('Offer - Documents Generator');
}

/** Back to the gallery and forward again, with the answers kept. */
async function expectKeptThroughHistory(page: Page) {
  await page.goBack();
  await expect(
    page.getByRole('link', {name: 'Offer', exact: true}),
  ).toBeFocused();
  await expect(page.getByText('Unfinished', {exact: true})).toBeVisible();
  await expect(page).toHaveTitle('Documents Generator');

  await page.goForward();
  await expectForm(page, 'Offer');
  await expectAnswers(page);
}

async function expectAnswersInDocument(page: Page) {
  const saved = await download(page);
  expect(saved.name).toBe('Offer.docx');
  for (const answer of [
    'Client: Ada Lovelace',
    'Address: 1 Example Street',
    'Start date: 4 January 2027',
    'Office: Taguig',
    'City: Bristol',
    'Remote: ☒',
  ]) {
    expect(saved.text).toContain(answer);
  }
  await expect(
    page.getByText('Offer.docx downloaded.', {exact: true}),
  ).toBeVisible();
  await expectAnswers(page);
}

test('uploads a template, fills it in and downloads the document', async ({
  page,
}) => {
  await uploadAndOpen(page);
  await fillIn(page);
  await expectKeptThroughHistory(page);
  await expectAnswersInDocument(page);

  // Downloaded answers are not lost work, and a reload empties the form.
  expect(await reloadAsking(page)).toBe(false);
  const client = page.getByRole('textbox', {name: 'Client'});
  await expect(client).toHaveValue('');
  await client.fill('Grace');
  expect(await reloadAsking(page)).toBe(true);
});
