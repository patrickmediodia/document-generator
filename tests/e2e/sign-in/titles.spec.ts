/* Checks that the browser's tab names the page as the session changes. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {
  leaveThumbnailsUnanswered,
  test,
  upload,
} from '../helpers/pictured-uploads';
import {login, signOut} from '../helpers/sign-in';
import {openForm} from '../helpers/signed-in-form';

const signIn = `Sign in - ${app.appName}`;

async function startTitled(page: Page, name: string) {
  await page.goto('/');
  await login(page, 'member');
  await upload(page, name);
  await openForm(page, name);
  await expect(page).toHaveTitle(`${name} - ${app.appName}`);
  // Chromium would report a picture that the session's end cuts off.
  await leaveThumbnailsUnanswered(page);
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
  await startTitled(page, `Title expiry ${browserName}`);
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
  await startTitled(page, `Title exit ${browserName}`);
  const tab = await context.newPage();
  await tab.goto('/');
  await expect(tab).toHaveTitle(app.appName);
  await leaveThumbnailsUnanswered(tab);
  await signOut(tab);
  await expect(tab).toHaveTitle(signIn);
  await expect(page).toHaveTitle(signIn);
});
