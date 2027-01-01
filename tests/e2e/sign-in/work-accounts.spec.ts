/* Checks that one account's open work stays its own. */
import {expect} from '@playwright/test';
import type {BrowserContext, Page} from '@playwright/test';

import {leaveStoredFilesUnanswered, test} from '../helpers/pictured-uploads';
import {
  person,
  signedInProfile,
  signInAtDex,
  switchDexAccount,
  takeSession,
} from '../helpers/sign-in';
import {field, openForm, startForm} from '../helpers/signed-in-form';

/** Signs out from a second tab, as an open form covers the first one's. */
async function signOut(context: BrowserContext) {
  const tab = await context.newPage();
  await tab.goto('/');
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  await tab
    .getByRole('dialog')
    .getByRole('button', {name: 'Sign out'})
    .press('Enter');
  await expect(
    tab.getByRole('status').filter({hasText: 'signed out'}),
  ).toBeVisible();
  await tab.close();
}

async function leave(page: Page) {
  return page.evaluate(() => window.dispatchEvent(new Event('blur')));
}

async function comeBack(page: Page) {
  return page.evaluate(() => window.dispatchEvent(new Event('focus')));
}

test('a silent switch is found on return', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  await startForm(page, `Missed ${browserName}`);
  const other = await signedInProfile(browser, baseURL, 'other');
  await takeSession(page, other);
  // Nothing has told the tab, so the answers that it already shows stay.
  await expect(field(page)).toHaveValue('Unsent');
  await leave(page);
  const checked = page.waitForResponse('**/api/session');
  await comeBack(page);
  await checked;
  await expect(field(page)).toHaveValue('');
  await other.close();
});

test('each browser profile keeps its own account, work and sign-out', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  const name = `Profiles ${browserName}`;
  await startForm(page, name);
  const other = await signedInProfile(browser, baseURL, 'other');
  await leaveStoredFilesUnanswered(other);
  await openForm(other, name);
  await expect(field(other)).toHaveValue('');
  await field(other).fill('Namesake');
  await signOut(other.context());
  await expect(other.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await leave(page);
  await comeBack(page);
  await expect(field(page)).toHaveValue('Unsent');
  const saved = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  expect(await (await saved).failure()).toBeNull();
  await other.close();
});

/** Collects what any tab logs, and what tabs tell each other. */
async function listen(context: BrowserContext) {
  const logged: string[] = [];
  const messages: unknown[] = [];
  context.on('console', (message) => logged.push(message.text()));
  await context.exposeFunction('heard', (message: unknown) => {
    messages.push(message);
  });
  await context.addInitScript(() => {
    window.BroadcastChannel = class extends BroadcastChannel {
      override postMessage(message: unknown) {
        void window.heard(message);
        super.postMessage(message);
      }
    };
  });
  return {logged, messages};
}

const signals = new Set<unknown>([
  'changed',
  'leaving',
  'signedOut',
  'logoutFailed',
]);

declare global {
  interface Window {
    heard: (message: unknown) => Promise<void>;
  }
}

test('tells other tabs and the console no name, tag or answer', async ({
  page,
  context,
  browserName,
}) => {
  const heard = await listen(context);
  await startForm(page, `Quiet ${browserName}`);
  const tag = (await person(page))?.tag ?? '';
  const saved = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await saved;
  await signInAtDex(await switchDexAccount(page), 'other');
  await expect(field(page)).toHaveValue('');
  await signOut(context);
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await expect.poll(() => heard.messages).toContain('signedOut');
  // Compared here, so that a failure prints no value that was sent.
  expect(heard.messages.every((message) => signals.has(message))).toBe(true);
  const secrets = [tag, 'Unsent', 'Sam', 'example.org'];
  expect(
    heard.logged.some((line) => secrets.some((text) => line.includes(text))),
  ).toBe(false);
  const stored = await page.evaluate(() =>
    JSON.stringify([
      localStorage,
      sessionStorage,
      window.history.state,
      document.cookie,
    ]),
  );
  expect(secrets.some((text) => stored.includes(text))).toBe(false);
});
