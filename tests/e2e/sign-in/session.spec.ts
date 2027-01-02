/* Checks who the API lets in, with the app and a real sign-in at Dex. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {errorStatus} from '../helpers/page-errors';
import {leaveThumbnailsUnanswered, test} from '../helpers/pictured-uploads';
import {login, person, signInAtDex, switchDexAccount} from '../helpers/sign-in';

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

test.beforeEach(async ({page}) => {
  await page.goto('/');
});

test('resumes the first tab after signing in from the second', async ({
  page,
}) => {
  await login(page, 'member');
  const tag = await member(page);
  const status = await page.evaluate(async (account) => {
    const response = await fetch('/api/templates', {
      headers: {'X-Document-Account': account},
    });
    return response.status;
  }, tag);
  expect(status).toBe(200);
  await expect(page.getByRole('button', {name: 'Sign out'})).toBeVisible();
});

test('even administrators need membership and a refusal ends the old session', async ({
  page,
}) => {
  await login(page, 'admin');
  expect((await person(page))?.admin).toBe(true);
  await signInAtDex(await switchDexAccount(page), 'outsider');
  const signedOut = (await person(page)) === null;
  expect(signedOut).toBe(true);
});

test('signing out at Dex ends the app session', async ({page}) => {
  // Chromium would report a picture that the sign-out cuts off.
  await leaveThumbnailsUnanswered(page);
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
    // Chromium would report a picture that the switch cuts off.
    await leaveThumbnailsUnanswered(page);
    await login(page, 'member');
    const tag = await member(page);
    await signInAtDex(await switchDexAccount(page), 'other');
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
