/* Checks the API with a test form and a real sign-in at Dex. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {errorStatus, test} from '../helpers/page-errors';

async function login(page: Page, account: string) {
  const tab = page.context().waitForEvent('page');
  await page.getByRole('link', {name: 'Sign in'}).click();
  const provider = await tab;
  await provider.getByLabel('Email Address').fill(`${account}@example.org`);
  await provider.getByLabel('Password').fill('password');
  await provider.getByRole('button', {name: 'Login'}).click();
  await provider.waitForURL(
    account === 'outsider' ? '/?sign_in=not_allowed' : '/',
  );
  await provider.close();
}

function parsePerson(user: unknown) {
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

async function person(page: Page) {
  const data = await page.evaluate(async (): Promise<unknown> =>
    (await fetch('/api/session')).json(),
  );
  if (typeof data === 'object' && data !== null && 'person' in data) {
    return parsePerson(data.person);
  }
  throw new Error('Expected a session');
}

// Compare in memory. A failing assertion must never print an account tag.
function sameAccount(left: string, right: string) {
  return left === right;
}

async function member(page: Page) {
  const user = await person(page);
  if (!user) {
    throw new Error('Expected a signed-in user');
  }
  expect(user.name).toBe('Sam');
  expect(user.admin).toBe(false);
  return user.tag;
}

async function switchDexAccount(page: Page) {
  // Keep the app session while asking Dex to prompt for another account.
  await page.context().clearCookies({domain: '127.0.0.1'});
}

test.beforeEach(async ({page}) => {
  await page.goto('/');
});

test('resumes the first tab after signing in from the second', async ({
  page,
}) => {
  const answer = page.getByLabel('Answer');
  await answer.fill('Unsent');
  await login(page, 'member');
  const tag = await member(page);
  const status = await page.evaluate(async (account) => {
    const response = await fetch('/api/templates', {
      headers: {'X-Document-Account': account},
    });
    return response.status;
  }, tag);
  expect(status).toBe(200);
  await expect(answer).toHaveValue('Unsent');
});

test('even administrators need membership and a refusal ends the old session', async ({
  page,
}) => {
  await login(page, 'admin');
  expect((await person(page))?.admin).toBe(true);
  await switchDexAccount(page);
  await login(page, 'outsider');
  const signedOut = (await person(page)) === null;
  expect(signedOut).toBe(true);
});

test('signing out at Dex ends the app session', async ({page}) => {
  await login(page, 'member');
  await member(page);
  const provider = await page.context().newPage();
  await provider.goto('http://127.0.0.1:18556/logout');
  await provider.getByRole('button', {name: 'Log Out'}).click();
  await expect.poll(async () => (await person(page)) === null).toBe(true);
});

test.describe('refusals', () => {
  // Only Chromium reports HTTP errors in the console.
  test.use({
    expectedErrors: async ({browserName}, use) => {
      await use(browserName === 'chromium' ? [errorStatus(403)] : []);
    },
  });

  test('refuses work checked before a namesake signed in', async ({page}) => {
    await login(page, 'member');
    const tag = await member(page);
    await switchDexAccount(page);
    await login(page, 'other');
    const replacement = await member(page);
    expect(sameAccount(replacement, tag)).toBe(false);
    const result = await page.evaluate(async (account) => {
      const response = await fetch('/api/templates', {
        method: 'POST',
        headers: {'X-Document-Account': account},
        body: 'Unsent',
      });
      const data: unknown = await response.json();
      return {
        status: response.status,
        code:
          typeof data === 'object' &&
          data !== null &&
          'code' in data &&
          data.code,
      };
    }, tag);
    expect(result).toStrictEqual({status: 403, code: 'account_changed'});
    expect(sameAccount(await member(page), replacement)).toBe(true);
  });

  test('refuses a POST from a second origin on the same site', async ({
    page,
  }) => {
    await login(page, 'member');
    const neighbor = await page.context().newPage();
    await neighbor.route('http://localhost:18558/', async (route) => {
      await route.fulfill({
        contentType: 'text/html',
        body: '<form action="http://localhost:18557/api/session/logout" method="post"><button>Submit</button></form>',
      });
    });
    await neighbor.goto('http://localhost:18558/');
    const posted = neighbor.waitForResponse('**/api/session/logout');
    await neighbor.getByRole('button').click();
    const response = await posted;
    expect(response.status()).toBe(403);
    const data: unknown = await response.json();
    expect(data).toMatchObject({code: 'request_not_allowed'});
    await member(page);
  });
});
