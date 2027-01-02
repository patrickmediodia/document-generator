/* Checks how the page locks, clears and recovers a member's work. */
import {expect} from '@playwright/test';
import type {Browser, Page} from '@playwright/test';
import app from '../../../frontend/src/app-name.json' with {type: 'json'};

import {holdRequests} from '../helpers/hold-requests';
import {errorStatus} from '../helpers/page-errors';
import {test, upload} from '../helpers/pictured-uploads';
import {
  login,
  signInAtDex,
  signOut,
  switchDexAccount,
} from '../helpers/sign-in';
import {field, openForm, startForm} from '../helpers/signed-in-form';

async function refuseAfterSwitch(
  page: Page,
  browser: Browser,
  baseURL: string | undefined,
) {
  const other = await browser.newPage({baseURL: baseURL ?? ''});
  await other.goto('/');
  await login(other, 'other');
  const replacement = await other.context().cookies(baseURL);
  await page.context().addCookies(replacement);
  await other.close();
  const refused = page.waitForResponse('**/documents');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  const response = await refused;
  expect(response.status()).toBe(403);
  const data: unknown = await response.json();
  expect(data).toMatchObject({code: 'account_changed'});
}

test.describe('a draft that the server refuses', () => {
  test.use({
    expectedErrors: async ({browserName}, use) => {
      await use(browserName === 'chromium' ? [errorStatus(403)] : []);
    },
  });

  test('a missed notification cannot submit the form under a namesake', async ({
    page,
    browser,
    baseURL,
    browserName,
  }) => {
    await startForm(page, `Race ${browserName}`);
    await refuseAfterSwitch(page, browser, baseURL);
    await expect(field(page)).toHaveValue('');
  });

  test('discards a rejected draft even if the session recheck fails', async ({
    page,
    browser,
    baseURL,
    browserName,
  }) => {
    await startForm(page, `Discard ${browserName}`);
    const original = await page.context().cookies(baseURL);
    await page.route(
      '/api/session',
      async (route) => {
        await route.fulfill({json: {}});
      },
      {times: 1},
    );
    await refuseAfterSwitch(page, browser, baseURL);
    const retry = page.getByRole('button', {name: 'Check again'});
    await expect(retry).toBeFocused();
    const draft = field(page);
    await expect(draft).toBeHidden();
    await page.context().addCookies(original);
    await retry.press('Enter');
    await expect(draft).toHaveValue('');
  });
});

async function expectFreshHome(page: Page) {
  await expect(page).toHaveURL('/');
  await expect(page.getByRole('heading', {name: 'Templates'})).toBeVisible();
  await expect(field(page)).toHaveCount(0);
  const exposed = await page.evaluate(() =>
    /Unsent|[a-f0-9]{64}/u.test(
      JSON.stringify([localStorage, sessionStorage, window.history.state]),
    ),
  );
  expect(exposed).toBe(false);
}

function countFileRequests(page: Page) {
  const counts = {submissions: 0, downloads: 0, staleReads: 0};
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname;
    if (path.endsWith('/documents')) {
      counts.submissions += 1;
    } else if (path.startsWith('/api/downloads/')) {
      counts.downloads += 1;
    } else if (
      path.startsWith('/api/templates/') &&
      !path.endsWith('/thumbnail')
    ) {
      counts.staleReads += 1;
    }
  });
  return counts;
}

async function retryExpiredSignIn(page: Page) {
  const link = page.getByRole('link', {name: /Sign in/u});
  await expect(link).toBeFocused();
  const warning = page.getByRole('alert');
  await expect(warning).toHaveText(
    'You’ve been signed out. Any unsaved answers were lost. Sign in to start again.',
  );
  const draft = field(page);
  await expect(draft).toHaveCount(0);
  await login(page, 'outsider');
  const again = page.getByRole('button', {name: 'Check again'});
  await again.press('Enter');
  await expect(warning).toContainText('not signed in yet');
  await expect(again).toBeFocused();
  await expect(warning).toContainText('unsaved answers were lost');
  await page.context().clearCookies({domain: '127.0.0.1'});
  await login(page, 'member');
  return draft;
}

test.describe('an expired session', () => {
  test.use({
    expectedErrors: async ({browserName}, use) => {
      await use(browserName === 'chromium' ? [errorStatus(401)] : []);
    },
  });
  test('starts at home after a refusal and retry without resending the download', async ({
    page,
    context,
    browserName,
  }) => {
    const name = `Expiry ${browserName}`;
    await startForm(page, name);
    const started = await page.evaluate(() => performance.timeOrigin);
    const counts = countFileRequests(page);
    await context.clearCookies();
    const button = page.getByRole('button', {name: 'Download Word file'});
    await button.press('Enter');
    const draft = await retryExpiredSignIn(page);
    await expectFreshHome(page);
    await page.goBack();
    await expectFreshHome(page);
    expect(await page.evaluate(() => performance.timeOrigin)).toBe(started);
    expect(counts).toStrictEqual({
      staleReads: 0,
      submissions: 1,
      downloads: 0,
    });
    await openForm(page, name);
    await expect(draft).toHaveValue('');
    await draft.fill('Fresh');
    const download = page.waitForEvent('download');
    await button.press('Enter');
    await download;
    expect(counts).toMatchObject({submissions: 2, downloads: 1});
  });
});

test('sign-out clears open work in other tabs, including for the same account', async ({
  page,
  context,
  browserName,
}) => {
  await startForm(page, `Exit ${browserName}`);
  const tab = await context.newPage();
  await tab.goto('/');
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  const dialog = tab.getByRole('dialog');
  await expect(dialog).toContainText('work account');
  await dialog.getByRole('button', {name: 'Sign out'}).press('Enter');
  await expect(tab.getByRole('status')).toContainText('signed out');
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await context.clearCookies({domain: '127.0.0.1'});
  await login(page, 'member');
  await expect(field(page)).toHaveValue('');
});

test('restarts an interrupted list when the gallery code arrives late', async ({
  page,
}) => {
  await page.goto('/');
  await login(page, 'member');
  await expect(page.getByRole('button', {name: 'Sign out'})).toBeVisible();
  const releaseCode = await holdRequests(page, /\/_library-[^/]+\.js$/u);
  const releaseList = await holdRequests(page, '/api/templates');
  const loading = page.waitForRequest('/api/templates');
  await page.reload();
  await loading;
  const checked = page.waitForResponse('/api/session');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await checked;
  await expect(page.getByRole('button', {name: 'Sign out'})).toBeVisible();
  releaseList();
  releaseCode();
  await expect(page.getByRole('button', {name: 'Upload'})).toBeEnabled();
});

test('recovers when the tab signing out closes before confirmation', async ({
  page,
  context,
  browserName,
}) => {
  await startForm(page, `Closed ${browserName}`);
  await page.clock.install();
  const tab = await context.newPage();
  await tab.goto('/');
  await tab.route('**/api/session/logout', () => undefined);
  await signOut(tab);
  await expect(page.getByText('Signing out…')).toBeVisible();
  await tab.close();
  await context.clearCookies();
  await page.clock.fastForward(11000);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('alert')).toContainText(
    'Make sure you’re signed out before you leave this computer.',
  );
  await expect(field(page)).toBeHidden();
  const check = page.getByRole('button', {name: 'Check again'});
  await expect(check).toBeFocused();
  await check.press('Enter');
  await login(page, 'member');
  await expect(field(page)).toHaveValue('');
});

async function sendSessionSignal(page: Page, signal: string) {
  await page.evaluate((message) => {
    const channel = new BroadcastChannel('document-session');
    channel.postMessage(message);
    channel.close();
  }, signal);
}

test('late sign-out confirmation preserves answers entered after recovery', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Delayed ${browserName}`);
  await page.clock.install();
  await sendSessionSignal(page, 'leaving');
  await expect(page.getByText('Signing out…')).toBeVisible();
  await page.clock.fastForward(11000);
  await page.getByRole('button', {name: 'Check again'}).press('Enter');
  const draft = field(page);
  await expect(draft).toHaveValue('');
  await draft.fill('Fresh');
  const refreshing = page.waitForRequest('/api/templates');
  await sendSessionSignal(page, 'signedOut');
  const refreshed = await (await refreshing).response();
  await refreshed?.finished();
  await expect(draft).toHaveValue('Fresh');
  await page.context().clearCookies();
  await sendSessionSignal(page, 'signedOut');
  await login(page, 'member');
  await expect(draft).toHaveValue('');
});

async function expectCoveredUntilFocus(page: Page) {
  const draft = field(page);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect(draft).toBeHidden();
  const checked = page.waitForResponse('/api/session');
  await sendSessionSignal(page, 'signedOut');
  await (await checked).finished();
  const release = await holdRequests(page, '/api/session');
  await expect(page.getByText(`Opening ${app.appName}…`)).toBeVisible();
  await expect(draft).toBeHidden();
  const returning = page.waitForRequest('/api/session');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await returning;
  await expect(draft).toBeHidden();
  release();
  await expect(draft).toHaveValue('Unsent');
}

test('a late sign-out keeps a blurred form locked until a fresh check on focus', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Locked ${browserName}`);
  const counts = countFileRequests(page);
  const draft = field(page);
  const button = page.getByRole('button', {name: 'Download Word file'});
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  const checked = page.waitForResponse('/api/session');
  await sendSessionSignal(page, 'signedOut');
  await (await checked).finished();
  await button.press('Enter');
  const release = await holdRequests(page, '/api/session');
  const returning = page.waitForRequest('/api/session');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await returning;
  await expect(draft).toHaveValue('Unsent');
  expect(counts.submissions).toBe(0);
  const download = page.waitForEvent('download');
  release();
  await download;
  expect(counts.submissions).toBe(1);
});

async function expectHomeAfterExpiry(page: Page) {
  await expect(page.getByRole('alert')).toContainText(
    'unsaved answers were lost',
  );
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expectFreshHome(page);
}

for (const {result, json, text, verify} of [
  {
    result: 'failed',
    json: {},
    text: `Couldn’t open ${app.appName}`,
    verify: expectCoveredUntilFocus,
  },
  {
    result: 'expired',
    json: {sign_in: true, person: null},
    text: 'Sign in',
    verify: expectHomeAfterExpiry,
  },
]) {
  test(`a late sign-out keeps work covered after a second blur (session ${result})`, async ({
    page,
    browserName,
  }) => {
    await startForm(page, `Return ${result} ${browserName}`);
    await page.evaluate(() => window.dispatchEvent(new Event('blur')));
    await expect(field(page)).toBeVisible();
    await page.route(
      '/api/session',
      async (route) => {
        await route.fulfill({json});
      },
      {times: 1},
    );
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await expect(page.getByText(text, {exact: true})).toBeVisible();
    await verify(page);
  });
}

test.describe('sign-out retry', () => {
  test.use({
    expectedErrors: async ({browserName}, use) => {
      await use(browserName === 'chromium' ? [errorStatus(403)] : []);
    },
  });

  test.beforeEach(async ({page}) => {
    await page.goto('/');
  });

  test('a stale retry leaves a namesake’s new answers intact', async ({
    page,
    context,
    browserName,
  }) => {
    await login(page, 'member');
    const name = `Retry ${browserName}`;
    await upload(page, name);
    await page.route(
      '/api/session/logout',
      async (route) => {
        await route.fulfill({status: 200});
      },
      {times: 1},
    );
    await page.getByRole('button', {name: 'Sign out'}).press('Enter');
    await page
      .getByRole('dialog')
      .getByRole('button', {name: 'Sign out'})
      .press('Enter');
    const retry = page.getByRole('button', {name: 'Try again'});
    await expect(retry).toBeFocused();
    await signInAtDex(await switchDexAccount(page), 'other');
    const tab = await context.newPage();
    await tab.goto('/');
    await openForm(tab, name);
    const draft = field(tab);
    await draft.fill('Fresh');
    const response = page.waitForResponse('/api/session/logout');
    await retry.press('Enter');
    expect((await response).status()).toBe(403);
    await expect(page.getByRole('button', {name: 'Sign out'})).toBeVisible();
    await expect(retry).toBeHidden();
    await expect(draft).toHaveValue('Fresh');
  });
});
