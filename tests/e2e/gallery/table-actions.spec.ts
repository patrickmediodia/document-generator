/* Follows the same template through row actions and layout changes. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {chooseFile} from '../helpers/files';
import {holdRequests} from '../helpers/hold-requests';
import {
  addDocument,
  addTemplates,
  storedUpload,
  test,
} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';

import {chooseView} from '../helpers/toolbar';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

async function switchDuringDelete(page: Page) {
  const releaseDelete = await holdRequests(page, '/api/templates/*');
  await button(page, 'Delete Offer').press('Enter');
  await chooseView(page, 'Gallery');
  await expect(button(page, 'Delete Offer')).toBeDisabled();
  await expect(button(page, 'Delete Offer 2')).toBeEnabled();
  await button(page, 'Delete Offer').press('Enter');
  releaseDelete();
}

test('keeps pending deletion and Undo on the right template across views', async ({
  page,
  request,
}) => {
  const said = await recordAnnouncements(page);
  await addTemplates(request, 'Offer 2');
  const id = await addDocument(
    request,
    'Offer',
    storedUpload('Offer', 'Offer.docx').buffer,
  );
  await page.goto('/');
  await chooseView(page, 'Table');
  const sent: string[] = [];
  page.on('request', (req) => {
    if (req.method() !== 'GET') {
      sent.push(`${req.method()} ${new URL(req.url()).pathname}`);
    }
  });
  await switchDuringDelete(page);
  await expect
    .poll(() => said.join(' '))
    .toContain('"Offer" is in the recycle bin.');
  const releaseUndo = await holdRequests(page, '/api/recycle-bin/*/restore');
  await button(page, 'Undo').click();
  await chooseView(page, 'Table');
  await expect(button(page, 'Undo')).toBeDisabled();
  await button(page, 'Undo').press('Enter');
  releaseUndo();
  await expect.poll(() => said.join(' ')).toContain('"Offer" is back.');
  await expect(
    page.getByRole('link', {name: 'Offer', exact: true}),
  ).toBeFocused();
  expect(sent).toStrictEqual([
    `DELETE /api/templates/${id}`,
    `POST /api/recycle-bin/${id}/restore`,
  ]);
});

test('finds a duplicate in Table after switching during upload', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer 2');
  await page.goto('/');
  await chooseView(page, 'Table');
  const file = storedUpload('Offer', 'Offer.docx');
  await chooseFile(page, file);
  await expect(page.getByText('Offer uploaded.', {exact: true})).toBeVisible();
  const release = await holdRequests(page, '/api/templates?*');
  await chooseView(page, 'Gallery');
  await chooseFile(page, {...file, name: 'Copy.docx'});
  await chooseView(page, 'Table');
  await expect(button(page, 'Upload')).toBeDisabled();
  release();
  await expect(
    page.getByText('This template is already here.', {exact: true}),
  ).toBeVisible();
  await button(page, 'Show template').press('Enter');
  await expect(
    page.getByRole('heading', {name: 'Offer', exact: true}),
  ).toBeFocused();
  await expect(page.getByRole('table').getByRole('link')).toHaveCount(2);
});

test.describe(() => {
  test.use(causesErrors(errorStatus(503)));
  test('retries a failed deletion from Table', async ({page, request}) => {
    await addTemplates(request, 'Offer', 'Offer 2');
    await page.goto('/');
    await page.route(
      '/api/templates/*',
      (route) =>
        route.fulfill({
          status: 503,
          json: {code: 'server_busy', message: 'Busy.'},
        }),
      {times: 1},
    );
    await button(page, 'Delete Offer').click();
    await chooseView(page, 'Table');
    await expect(page.getByText('Couldn\'t delete "Offer".')).toBeVisible();
    await button(page, 'Try again').press('Enter');
    await expect(button(page, 'Undo')).toBeVisible();
    await expect(page.getByRole('table').getByRole('link')).toHaveText(
      'Offer 2',
    );
  });
});
