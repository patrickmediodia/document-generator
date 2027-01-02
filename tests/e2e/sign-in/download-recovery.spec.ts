/* Checks what a member can do when a download does not go as asked. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {holdAnswer} from '../helpers/hold-requests';
import {test} from '../helpers/pictured-uploads';
import {signInAtDex, switchDexAccount} from '../helpers/sign-in';
import {field, startForm} from '../helpers/signed-in-form';

test('clears answers on a switch to a namesake during a download', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Switch ${browserName}`);
  const saved: string[] = [];
  page.on('download', (file) => saved.push(file.suggestedFilename()));
  const made = await holdAnswer(page, '**/documents');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await made.answer;
  await signInAtDex(await switchDexAccount(page), 'other');
  await expect(field(page)).toHaveValue('');
  await made.release();
  await page.goBack();
  await page.goForward();
  await expect(field(page)).toHaveValue('');
  expect(saved).toStrictEqual([]);
});

test('offers keyboard recovery without saving after a failed download check', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Recheck ${browserName}`);
  let downloaded = false;
  page.on('download', () => {
    downloaded = true;
  });
  await page.route(
    '/api/session',
    async (route) => {
      await route.fulfill({json: {}});
    },
    {times: 1},
  );
  const checked = page.waitForResponse('/api/session');
  await page.getByRole('button', {name: 'Download Word file'}).press('Enter');
  await checked;
  const check = page.getByRole('button', {name: 'Check again'});
  await expect(check).toBeFocused();
  await expect(page.getByRole('alert')).toContainText(
    'Couldn’t check your session',
  );
  await check.press('Enter');
  await expect(field(page)).toHaveValue('Unsent');
  expect(downloaded).toBe(false);
});

async function expireFirstRequest(page: Page) {
  let posts = 0;
  page.on('request', (request) => {
    if (request.url().endsWith('/documents')) {
      posts += 1;
    }
  });
  await page.route(
    '**/documents',
    async (route) => {
      await route.fulfill({contentType: 'text/plain', body: 'expired\n'});
    },
    {times: 1},
  );
  return () => posts;
}

async function retryDownload(page: Page, browserName: string) {
  const retry = page.getByRole('button', {name: 'Try again'});
  const download = page.waitForEvent('download');
  await retry.press('Enter');
  const file = await download;
  expect(await file.failure()).toBeNull();
  expect(file.suggestedFilename()).toBe(`Handoff ${browserName}.docx`);
}

test('checks browser downloads before a manual retry on a narrow screen', async ({
  page,
  browserName,
}) => {
  const said = await recordAnnouncements(page);
  await page.setViewportSize({width: 320, height: 568});
  await page.goto('/');
  await expect(page.getByRole('main')).toContainText(
    'Protect your downloads folder',
  );
  await startForm(page, `Handoff ${browserName}`);
  const count = await expireFirstRequest(page);
  await page.getByRole('button', {name: 'Download Word file'}).press('Enter');
  const warning = page.getByText(
    'We couldn’t confirm the download. Check your browser’s downloads before trying again.',
  );
  await expect(warning).toBeInViewport();
  const retry = page.getByRole('button', {name: 'Try again'});
  await expect(retry).toBeInViewport();
  await expect(field(page)).toHaveValue('Unsent');
  await expect
    .poll(() => said.join(' '))
    .toContain('We couldn’t confirm the download.');
  expect(count()).toBe(1);
  await retryDownload(page, browserName);
  await expect(
    page.getByText('Download requested. Check your browser’s downloads.'),
  ).toBeInViewport();
  expect(count()).toBe(2);
  await page.keyboard.press('Escape');
  await expect(
    page.getByRole('dialog', {name: 'Close without saving?'}),
  ).toBeVisible();
});
