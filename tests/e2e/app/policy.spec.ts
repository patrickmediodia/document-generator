/* Checks that pages that go wrong keep the policy, with nothing blocked. */
import {Buffer} from 'node:buffer';

import {expect} from '@playwright/test';
import type {Response} from '@playwright/test';

import {chooseFile, wordUpload} from '../helpers/files';
import {test} from '../helpers/library';
import {causesErrors, errorStatus} from '../helpers/page-errors';

function expectPolicy(response: Response | null) {
  expect(response?.headers()['content-security-policy']).toContain(
    "default-src 'none'",
  );
}

test('keeps the policy and offers the gallery on an unknown path', async ({
  page,
}) => {
  const response = await page.goto('/nope');
  expect(response?.status()).toBe(200);
  expectPolicy(response);
  await expect(
    page.getByRole('heading', {name: 'Page not found'}),
  ).toBeVisible();
  await page.getByRole('link', {name: 'Back to templates'}).click();
  await expect(page).toHaveURL('/');
});

test.describe(() => {
  test.use(causesErrors(errorStatus(422)));

  test('keeps the policy when an upload is refused', async ({page}) => {
    expectPolicy(await page.goto('/'));
    const refusal = page.waitForResponse(
      (response) => response.request().method() === 'POST',
    );

    await chooseFile(page, {
      ...wordUpload('Broken.docx'),
      buffer: Buffer.from('not a Word file'),
    });

    expectPolicy(await refusal);
    await expect(
      page.getByRole('group', {name: "Couldn't upload Broken.docx."}),
    ).toBeVisible();
  });
});
