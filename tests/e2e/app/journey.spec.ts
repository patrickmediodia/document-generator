import {expect} from '@playwright/test';
import type {Dialog, Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {chooseFile, draggedFile, wordUpload} from '../helpers/files';
import {download, everyKind, expectForm} from '../helpers/form-template';
import {test, thumbnailPath} from '../helpers/library';
import {waitForMotion} from '../helpers/motion';
import {servePreview} from '../helpers/preview-route';
import {formDocument} from '../helpers/word-file';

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

  const refresh = page.waitForEvent(
    'requestfinished',
    (request) =>
      new URL(request.url()).pathname === '/api/templates' &&
      request.method() === 'GET',
  );
  await page.getByRole('button', {name: 'Delete Invoice'}).click();
  await expect(
    page.getByText('"Invoice" is in the recycle bin.', {exact: true}),
  ).toBeVisible();
  await expect(page.getByRole('heading', {level: 2})).toHaveText([
    'Offer letter',
  ]);

  await refresh;
  await waitForMotion(page);
  await page.close();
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

async function watchPreview(page: Page) {
  const requests: string[] = [];
  page.on('frameattached', () => requests.push('frame'));
  page.on('download', () => requests.push('download'));
  const adapters: string[] = [];
  page.on('request', (sent) => {
    const path = new URL(sent.url()).pathname;
    if (
      path.startsWith('/api/') &&
      path !== '/api/session' &&
      path !== '/api/templates'
    ) {
      requests.push(sent.headers()['x-preview-check'] ?? path);
    }
    if (/\/adapter(?:-[^/]+\.js|\.ts)$/u.test(path)) {
      adapters.push(path);
    }
  });
  await servePreview(page);
  return {requests, adapters};
}

/** Uploads the template with every kind of field, and opens its card. */
async function uploadAndOpen(page: Page) {
  const {requests, adapters} = await watchPreview(page);
  await page.goto('/');
  await chooseFile(page, {
    name: 'Offer.docx',
    mimeType: '',
    buffer: formDocument(everyKind),
  });

  expect(adapters).toHaveLength(0);
  await expect
    .poll(() => requests)
    .toStrictEqual([expect.stringMatching(thumbnailPath)]);
  await page.getByRole('link', {name: 'Offer', exact: true}).click();
  await expect(
    page.getByRole('dialog', {name: 'Preview of Offer', exact: true}),
  ).toBeVisible();
  await expect(
    page.getByText(
      'Shows the uploaded template with its empty fields as boxes, without your answers.',
    ),
  ).toBeVisible();
  await expect(page.getByRole('button', {name: 'Close'})).toBeFocused();
  await expect(page).toHaveURL('/');
  const preview = page.getByRole('region', {name: 'Preview', exact: true});
  await expect(preview).toContainText('First page');
  await preview.press('End');
  await expect(
    page.getByRole('toolbar', {name: 'Preview controls'}),
  ).toContainText('Page 2 of 2');
  await expect(preview.getByText('Final page')).toBeInViewport();
  expect(requests).toStrictEqual([
    expect.stringMatching(thumbnailPath),
    expect.stringMatching(/^\/api\/templates\/[^/]+\/preview$/u),
    '"current"',
  ]);
  expect(adapters).toHaveLength(1);
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expectForm(page, 'Offer');
  await expect(page).toHaveTitle(`Offer - ${app.appName}`);
}

/** Back asks, and keeping the form goes forward to it with the answers. */
async function expectAskedOnBack(page: Page) {
  const address = page.url();
  await page.goBack();
  await page.getByRole('button', {name: 'Keep editing'}).click();
  await expect(page).toHaveURL(address);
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
  await expectAskedOnBack(page);
  await expectAnswersInDocument(page);

  // Downloaded answers are not lost work, and a reload empties the form.
  expect(await reloadAsking(page)).toBe(false);
  const client = page.getByRole('textbox', {name: 'Client'});
  await expect(client).toHaveValue('');
  await client.fill('Grace');
  expect(await reloadAsking(page)).toBe(true);
});
