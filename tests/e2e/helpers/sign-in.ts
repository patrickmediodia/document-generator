/* Signs people in at Dex, for the tests with sign-in. */
import {expect} from '@playwright/test';
import type {Browser, BrowserContext, Page} from '@playwright/test';

export async function signInAtDex(
  provider: Page,
  account: string,
): Promise<void> {
  await provider.getByLabel('Email Address').fill(`${account}@example.org`);
  await provider.getByLabel('Password').fill('password');
  await provider.getByRole('button', {name: 'Login'}).click();
  if (account === 'outsider') {
    await expect(provider.getByRole('alert')).toContainText('access');
  } else {
    await expect(
      provider.getByRole('button', {name: 'Sign out'}),
    ).toBeVisible();
  }
  await provider.close();
}

export async function login(page: Page, account: string): Promise<void> {
  const tab = page.context().waitForEvent('page');
  await page
    .getByRole('link', {name: 'Sign in (opens a new tab)'})
    .press('Enter');
  const provider = await tab;
  expect(await provider.evaluate(() => window.opener === null)).toBe(true);
  await signInAtDex(provider, account);
}

export async function signOut(tab: Page): Promise<void> {
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  await tab
    .getByRole('dialog')
    .getByRole('button', {name: 'Sign out'})
    .press('Enter');
}

/** Signs out from a second tab, as an open form covers the first one's. */
export async function signOutElsewhere(context: BrowserContext): Promise<void> {
  const tab = await context.newPage();
  await tab.goto('/');
  await signOut(tab);
  await expect(
    tab.getByRole('status').filter({hasText: 'signed out'}),
  ).toBeVisible();
  await tab.close();
}

interface Person {
  name: unknown;
  admin: unknown;
  tag: string;
}

function parsePerson(user: unknown): Person | null {
  if (user === null) {
    return null;
  }
  if (
    typeof user === 'object' &&
    'name' in user &&
    'is_administrator' in user &&
    'account_tag' in user &&
    typeof user.account_tag === 'string'
  ) {
    return {
      name: user.name,
      admin: user.is_administrator,
      tag: user.account_tag,
    };
  }
  throw new Error('Invalid user');
}

export async function person(page: Page): Promise<Person | null> {
  const data = await page.evaluate(async (): Promise<unknown> =>
    (await fetch('/api/session')).json(),
  );
  if (typeof data === 'object' && data !== null && 'person' in data) {
    return parsePerson(data.person);
  }
  throw new Error('Expected a session');
}

export async function switchDexAccount(page: Page): Promise<Page> {
  // Keep the app session while asking Dex to prompt for another account.
  await page.context().clearCookies({domain: '127.0.0.1'});
  const tab = await page.context().newPage();
  await tab.goto('/api/session/login');
  return tab;
}

/** Signs in with another browser profile, which has cookies of its own. */
export async function signedInProfile(
  browser: Browser,
  baseURL: string | undefined,
  account: string,
): Promise<Page> {
  const context = await browser.newContext({baseURL: baseURL ?? ''});
  const page = await context.newPage();
  await page.goto('/');
  await login(page, account);
  await expect(page.getByRole('button', {name: 'Sign out'})).toBeVisible();
  return page;
}

/** Gives this profile the app session of another, without telling any tab. */
export async function takeSession(page: Page, from: Page): Promise<void> {
  const app = new URL(page.url()).origin;
  await page.context().addCookies(await from.context().cookies(app));
}
