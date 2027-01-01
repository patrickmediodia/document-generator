/* Checks the API with the app and a real sign-in at Dex. */
import {expect} from '@playwright/test';
import type {Browser, Page} from '@playwright/test';

import {recordAnnouncements} from '../helpers/announced';
import {spawnConverter} from '../helpers/converter';
import {chooseFile} from '../helpers/files';
import {holdRequests} from '../helpers/hold-requests';
import {errorStatus, test as base} from '../helpers/page-errors';
import {run, wordPackage} from '../helpers/word-file';

// Prepares the stored preview and thumbnail of each template that is uploaded.
const test = base.extend<{preparesFiles: undefined}>({
  preparesFiles: [
    async ({page}, use) => {
      const converter = spawnConverter('pictures', page);
      await converter.says('connected');
      await use(undefined);
      await converter.stop();
    },
    {auto: true},
  ],
});

async function signInAtDex(provider: Page, account: string) {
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

async function login(page: Page, account: string) {
  const tab = page.context().waitForEvent('page');
  await page
    .getByRole('link', {name: 'Sign in (opens a new tab)'})
    .press('Enter');
  const provider = await tab;
  expect(await provider.evaluate(() => window.opener === null)).toBe(true);
  await signInAtDex(provider, account);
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
  const tab = await page.context().newPage();
  await tab.goto('/api/session/login');
  return tab;
}

async function openForm(page: Page, name: string) {
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
}

/** The status of the stored thumbnail of the template with this name. */
async function thumbnailStatus(page: Page, name: string) {
  const user = await person(page);
  const headers = {'X-Document-Account': user?.tag ?? ''};
  const list: unknown = await (
    await page.request.get('/api/templates', {headers})
  ).json();
  const entry = new RegExp(`"id":"([^"]+)","name":"${name}"`, 'u');
  const id = entry.exec(JSON.stringify(list))?.[1] ?? '';
  const response = await page.request.get(`/api/templates/${id}/thumbnail`, {
    headers: {...headers, 'X-Thumbnail': '1'},
  });
  return response.status();
}

/** A Word file with a page size, without which it gets no picture. */
function sizedUpload(name: string) {
  const size = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>';
  return {
    name: `${name}.docx`,
    mimeType: '',
    buffer: wordPackage(`<w:p>${run(`${name} {{Client}}`)}</w:p>${size}`),
  };
}

/** Uploads through the page, which gets the picture once it is ready. */
async function upload(page: Page, name: string) {
  const release = await holdRequests(page, '**/api/templates/*/thumbnail');
  await chooseFile(page, sizedUpload(name));
  await expect(page.getByRole('link', {name, exact: true})).toBeVisible();
  await expect.poll(async () => thumbnailStatus(page, name)).toBe(200);
  release();
}

async function startForm(page: Page, name: string) {
  await login(page, 'member');
  await upload(page, name);
  await openForm(page, name);
  await page.getByRole('textbox', {name: 'Client'}).fill('Unsent');
}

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

  test('a missed notification cannot submit the form under a namesake', async ({
    page,
    browser,
    baseURL,
    browserName,
  }) => {
    await startForm(page, `Race ${browserName}`);
    await refuseAfterSwitch(page, browser, baseURL);
    await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue('');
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
    const field = page.getByRole('textbox', {name: 'Client'});
    await expect(field).toBeHidden();
    await page.context().addCookies(original);
    await retry.press('Enter');
    await expect(field).toHaveValue('');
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

async function expectFreshHome(page: Page) {
  await expect(page).toHaveURL('/');
  await expect(page.getByRole('heading', {name: 'Templates'})).toBeVisible();
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveCount(0);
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
    'Your session ended. Unsaved answers were lost. Sign in again to start at home.',
  );
  const field = page.getByRole('textbox', {name: 'Client'});
  await expect(field).toHaveCount(0);
  await login(page, 'outsider');
  await page.getByRole('button', {name: 'Check again'}).press('Enter');
  await expect(link).toBeFocused();
  await expect(warning).toContainText('Unsaved answers were lost');
  await page.context().clearCookies({domain: '127.0.0.1'});
  await login(page, 'member');
  return field;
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
    const field = await retryExpiredSignIn(page);
    await expectFreshHome(page);
    await page.goBack();
    await expectFreshHome(page);
    expect(await page.evaluate(() => performance.timeOrigin)).toBe(started);
    expect(counts).toStrictEqual({staleReads: 0, submissions: 1, downloads: 0});
    await openForm(page, name);
    await expect(field).toHaveValue('');
    await field.fill('Fresh');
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
  await expect(dialog).toContainText('provider');
  await dialog.getByRole('button', {name: 'Sign out'}).press('Enter');
  await expect(tab.getByRole('status')).toContainText('signed out');
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await context.clearCookies({domain: '127.0.0.1'});
  await login(page, 'member');
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue('');
});

test('clears answers on a switch to a namesake during a download', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Switch ${browserName}`);
  const saved: string[] = [];
  page.on('download', (file) => saved.push(file.suggestedFilename()));
  let hold!: () => void;
  const held = new Promise<void>((resolve) => {
    hold = resolve;
  });
  let resume!: () => void;
  const release = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route('**/documents', async (route) => {
    const response = await route.fetch();
    hold();
    await release;
    await route.fulfill({response});
  });
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await held;
  await signInAtDex(await switchDexAccount(page), 'other');
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue('');
  resume();
  await page.unrouteAll({behavior: 'wait'});
  await page.goBack();
  await page.goForward();
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue('');
  expect(saved).toStrictEqual([]);
});

test('shows a member the stored pictures of another person’s template', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  const name = `Pictures ${browserName}`;
  await login(page, 'member');
  await upload(page, name);
  const other = await browser.newPage({baseURL: baseURL ?? ''});
  await other.goto('/');
  await login(other, 'other');
  const card = other.getByRole('listitem').filter({hasText: name});
  await expect
    .poll(async () =>
      card.evaluate((node) => node.querySelector('canvas')?.hidden),
    )
    .toBe(false);
  await other.getByRole('link', {name, exact: true}).click();
  await expect(other.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await other.close();
});

test('restarts an interrupted list when the gallery code arrives late', async ({
  page,
}) => {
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

test('a missed switch cannot release an earlier account’s document', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  await startForm(page, `Silent ${browserName}`);
  const other = await browser.newPage({baseURL: baseURL ?? ''});
  await other.goto('/');
  await login(other, 'other');
  let downloaded = false;
  page.on('download', () => {
    downloaded = true;
  });
  await page.route('**/documents', async (route) => {
    const response = await route.fetch();
    expect(response.status()).toBe(200);
    await page.context().addCookies(await other.context().cookies(baseURL));
    await route.fulfill({response});
  });
  const completed = page.waitForResponse('**/documents');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await completed;
  await expect
    .poll(async () =>
      downloaded
        ? 'downloaded'
        : await page.getByRole('textbox', {name: 'Client'}).inputValue(),
    )
    .toBe('');
  await other.close();
  expect(downloaded).toBe(false);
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
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  await tab
    .getByRole('dialog')
    .getByRole('button', {name: 'Sign out'})
    .press('Enter');
  await expect(page.getByText('Signing out…')).toBeVisible();
  await tab.close();
  await context.clearCookies();
  await page.clock.fastForward(11000);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('alert')).toContainText('couldn’t confirm');
  await expect(page.getByRole('textbox', {name: 'Client'})).toBeHidden();
  const check = page.getByRole('button', {name: 'Check again'});
  await expect(check).toBeFocused();
  await check.press('Enter');
  await login(page, 'member');
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue('');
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
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(
    'Unsent',
  );
  expect(downloaded).toBe(false);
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
  const field = page.getByRole('textbox', {name: 'Client'});
  await expect(field).toHaveValue('');
  await field.fill('Fresh');
  const checked = page.waitForResponse('/api/session');
  await sendSessionSignal(page, 'signedOut');
  await checked;
  await expect(field).toHaveValue('Fresh');
  await page.context().clearCookies();
  await sendSessionSignal(page, 'signedOut');
  await login(page, 'member');
  await expect(field).toHaveValue('');
});

async function expectCoveredUntilFocus(page: Page) {
  const field = page.getByRole('textbox', {name: 'Client'});
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect(field).toBeHidden();
  const checked = page.waitForResponse('/api/session');
  await sendSessionSignal(page, 'signedOut');
  await (await checked).finished();
  const release = await holdRequests(page, '/api/session');
  await expect(page.getByText('Checking your session…')).toBeVisible();
  await expect(field).toBeHidden();
  const returning = page.waitForRequest('/api/session');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await returning;
  await expect(field).toBeHidden();
  release();
  await expect(field).toHaveValue('Unsent');
}

test('a late sign-out keeps a blurred form covered until a fresh check on focus', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Covered ${browserName}`);
  await expectCoveredUntilFocus(page);
});

async function expectHomeAfterExpiry(page: Page) {
  await expect(page.getByRole('alert')).toContainText(
    'Unsaved answers were lost',
  );
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expectFreshHome(page);
}

for (const {result, json, text, verify} of [
  {
    result: 'failed',
    json: {},
    text: 'Couldn’t check your session',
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
    await expect(page.getByRole('textbox', {name: 'Client'})).toBeHidden();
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
    const retry = page.getByRole('button', {name: 'Retry sign-out'});
    await expect(retry).toBeFocused();
    await signInAtDex(await switchDexAccount(page), 'other');
    const tab = await context.newPage();
    await tab.goto('/');
    await openForm(tab, name);
    const field = tab.getByRole('textbox', {name: 'Client'});
    await field.fill('Fresh');
    const response = page.waitForResponse('/api/session/logout');
    await retry.press('Enter');
    expect((await response).status()).toBe(403);
    await expect(retry).toBeFocused();
    await expect(field).toHaveValue('Fresh');
  });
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
  await page.reload();
  await page.setViewportSize({width: 320, height: 568});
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
  await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(
    'Unsent',
  );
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
