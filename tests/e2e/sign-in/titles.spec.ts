/* Checks that the browser's tab names the page as the session changes. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {test, upload} from '../helpers/pictured-uploads';
import {login} from '../helpers/sign-in';

const signIn = `Sign in - ${app.appName}`;

async function openForm(page: Page, name: string) {
  await page.goto('/');
  await login(page, 'member');
  await upload(page, name);
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expect(page).toHaveTitle(`${name} - ${app.appName}`);
  // Chromium would report a picture that the session's end cuts off.
  await page.route('**/api/templates/*/thumbnail', () => undefined);
}

test('names the welcome page', async ({page}) => {
  await page.goto('/');
  await expect(page).toHaveTitle(signIn);
});

test('drops the template’s name when an open form’s session expires', async ({
  page,
  context,
  browserName,
}) => {
  await openForm(page, `Title expiry ${browserName}`);
  await context.clearCookies();
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await expect(page).toHaveTitle(signIn);
  await login(page, 'member');
  await expect(page).toHaveTitle(app.appName);
});

test('names the page after a sign-out, in both tabs', async ({
  page,
  context,
  browserName,
}) => {
  await openForm(page, `Title exit ${browserName}`);
  const tab = await context.newPage();
  await tab.goto('/');
  await expect(tab).toHaveTitle(app.appName);
  await tab.route('**/api/templates/*/thumbnail', () => undefined);
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  await tab
    .getByRole('dialog')
    .getByRole('button', {name: 'Sign out'})
    .press('Enter');
  await expect(tab).toHaveTitle(signIn);
  await expect(page).toHaveTitle(signIn);
});
