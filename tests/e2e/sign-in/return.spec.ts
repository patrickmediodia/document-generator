/* Checks that a return to the tab keeps the page, and sends nothing early. */
import {expect} from '@playwright/test';
import type {Browser, Locator, Page} from '@playwright/test';

import {test, upload} from '../helpers/pictured-uploads';
import {login} from '../helpers/sign-in';

/** Records the requests that would change something on the server. */
function watchWrites(page: Page) {
  const writes: string[] = [];
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() !== 'GET' && !path.startsWith('/api/session')) {
      writes.push(request.method());
    }
  });
  return writes;
}

/** Leaves the tab and comes back, with every check from then on held. */
async function leaveAndReturn(page: Page) {
  let release!: (json: object | undefined) => void;
  const released = new Promise<object | undefined>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/session', async (route) => {
    const json = await released;
    await (json === undefined ? route.continue() : route.fulfill({json}));
  });
  const checking = page.waitForRequest('**/api/session');
  await page.evaluate(() => {
    window.dispatchEvent(new Event('blur'));
    window.dispatchEvent(new Event('focus'));
  });
  await checking;
  return async (json?: object) => {
    const checked = page.waitForResponse('**/api/session');
    release(json);
    await checked;
  };
}

async function start(page: Page, name: string) {
  await page.goto('/');
  await login(page, 'member');
  await upload(page, name);
}

async function openForm(page: Page, name: string) {
  await start(page, name);
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
  const field = page.getByRole('textbox', {name: 'Client'});
  await field.fill('Unsent');
  return field;
}

async function openBin(page: Page) {
  await page.getByRole('button', {name: 'More'}).click();
  await page.getByRole('menuitem', {name: 'Recycle bin'}).click();
}

/** Where the window is scrolled to, and whether this still has focus. */
async function view(focused: Locator) {
  return focused.evaluate((element) => ({
    scrolled: window.scrollY,
    focused: element === document.activeElement,
  }));
}

test('keeps the form, and sends a download pressed with focus once checked', async ({
  page,
  browserName,
}) => {
  const field = await openForm(page, `Return form ${browserName}`);
  await field.focus();
  const writes = watchWrites(page);
  const answer = await leaveAndReturn(page);
  await expect(field).toHaveValue('Unsent');
  await expect(field).toBeFocused();
  await expect(page.getByText('Checking your session…')).toHaveCount(0);
  await page.getByRole('button', {name: 'Download Word file'}).click();
  expect(writes).toStrictEqual([]);
  const download = page.waitForEvent('download');
  await answer();
  await download;
  expect(writes).toStrictEqual(['POST']);
});

test('keeps the gallery’s place, and sends a deletion and a chosen file once checked', async ({
  page,
  browserName,
}) => {
  const name = `Return gallery ${browserName}`;
  await page.setViewportSize({width: 320, height: 568});
  await start(page, name);
  const remove = page.getByRole('button', {name: `Delete ${name}`});
  await remove.focus();
  const before = await view(remove);
  const writes = watchWrites(page);
  const answer = await leaveAndReturn(page);
  expect(await view(remove)).toStrictEqual(before);
  await remove.press('Enter');
  await upload(page, `${name} late`, async () => {
    expect(writes).toStrictEqual([]);
    await answer();
  });
  await expect.poll(() => [...writes].sort()).toStrictEqual(['DELETE', 'POST']);
});

async function startInBin(page: Page, name: string) {
  await start(page, name);
  await page.getByRole('button', {name: `Delete ${name}`}).click();
  await openBin(page);
}

test('sends a restore once checked', async ({page, browserName}) => {
  const name = `Return restore ${browserName}`;
  await startInBin(page, name);
  const restore = page.getByRole('button', {name: `Restore ${name}`});
  await expect(restore).toBeVisible();
  const writes = watchWrites(page);
  const answer = await leaveAndReturn(page);
  await restore.click();
  expect(writes).toStrictEqual([]);
  await answer();
  await expect.poll(() => writes).toStrictEqual(['POST']);
});

test('keeps the question open, and deletes for good once checked', async ({
  page,
  browserName,
}) => {
  const name = `Return purge ${browserName}`;
  await startInBin(page, name);
  await page.getByRole('button', {name: `Delete for good: ${name}`}).click();
  const question = page.getByRole('alertdialog');
  const writes = watchWrites(page);
  const answer = await leaveAndReturn(page);
  await question.getByRole('button', {name: 'Delete for good'}).click();
  await expect(question).toBeVisible();
  expect(writes).toStrictEqual([]);
  await answer();
  await expect.poll(() => writes).toStrictEqual(['DELETE']);
});

/** Asks for a PDF, and leaves the tab before the server hears of it. */
async function leaveWhilePreparing(page: Page) {
  let release!: () => void;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/documents', async (route) => {
    await released;
    await route.continue();
  });
  const downloads: string[] = [];
  page.on('download', (download) => downloads.push(download.url()));
  const sent = page.waitForRequest('**/documents');
  await page.getByRole('button', {name: 'Download PDF'}).click();
  await sent;
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  const answered = page.waitForResponse('**/documents');
  release();
  await answered;
  return downloads;
}

/** Signs another account, of the same name, into this profile. */
async function takeOver(page: Page, browser: Browser) {
  const other = await browser.newContext();
  const tab = await other.newPage();
  await tab.goto(new URL(page.url()).origin);
  await login(tab, 'other');
  await page.context().addCookies(await other.cookies());
  await other.close();
}

const endings = [
  {
    name: 'another account of the same name',
    change: takeOver,
    answer: undefined,
    shows: async (page: Page) =>
      expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(''),
  },
  {
    name: 'no session',
    change: async (page: Page) => page.context().clearCookies(),
    answer: undefined,
    shows: async (page: Page) =>
      expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible(),
  },
  {
    name: 'a failure',
    change: async () => Promise.resolve(),
    answer: {},
    shows: async (page: Page) =>
      expect(page.getByRole('button', {name: 'Check again'})).toBeVisible(),
  },
];

for (const ending of endings) {
  test(`sends nothing and clears or hides the answer on ${ending.name}`, async ({
    page,
    browser,
    browserName,
  }) => {
    const field = await openForm(page, `${ending.name} ${browserName}`);
    // Chromium would report a picture that the change cuts off.
    await page.route('**/api/templates/*/thumbnail', () => undefined);
    await ending.change(page, browser);
    const writes = watchWrites(page);
    const answer = await leaveAndReturn(page);
    await page.getByRole('button', {name: 'Download Word file'}).click();
    await expect(field).toHaveValue('Unsent');
    await answer(ending.answer);
    await ending.shows(page);
    expect(writes).toStrictEqual([]);
  });
}

test('a sign-out in another tab clears at once while the check is held', async ({
  page,
  context,
  browserName,
}) => {
  const field = await openForm(page, `Return exit ${browserName}`);
  await page.route('**/api/templates/*/thumbnail', () => undefined);
  const writes = watchWrites(page);
  const answer = await leaveAndReturn(page);
  await page.getByRole('button', {name: 'Download Word file'}).click();
  const tab = await context.newPage();
  await tab.route('**/api/templates/*/thumbnail', () => undefined);
  await tab.goto('/');
  await tab.getByRole('button', {name: 'Sign out'}).press('Enter');
  await tab
    .getByRole('dialog')
    .getByRole('button', {name: 'Sign out'})
    .press('Enter');
  await expect(field).toHaveCount(0);
  await answer();
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await expect(field).toHaveCount(0);
  expect(writes).toStrictEqual([]);
});

test('saves a download prepared while away once, after the return', async ({
  page,
  browserName,
}) => {
  await openForm(page, `Return away ${browserName}`);
  const downloads = await leaveWhilePreparing(page);
  const download = page.waitForEvent('download');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await download;
  expect(downloads).toHaveLength(1);
});

test('saves nothing prepared while away once another account takes over', async ({
  page,
  browser,
  browserName,
}) => {
  const field = await openForm(page, `Return swap ${browserName}`);
  await page.route('**/api/templates/*/thumbnail', () => undefined);
  const downloads = await leaveWhilePreparing(page);
  await takeOver(page, browser);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(field).toHaveValue('');
  expect(downloads).toStrictEqual([]);
});
