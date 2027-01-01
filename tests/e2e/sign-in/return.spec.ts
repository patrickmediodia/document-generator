/* Checks that a return to the tab keeps the page, and saves nothing early. */
import {expect} from '@playwright/test';
import type {Browser, Locator, Page} from '@playwright/test';

import {chooseFile} from '../helpers/files';
import {test, upload} from '../helpers/pictured-uploads';
import {login} from '../helpers/sign-in';
import {run, wordPackage} from '../helpers/word-file';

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

/** Leaves the tab and comes back, with the check on return held. */
async function leaveAndReturn(page: Page) {
  let release!: (json: object | undefined) => void;
  const released = new Promise<object | undefined>((resolve) => {
    release = resolve;
  });
  await page.route(
    '**/api/session',
    async (route) => {
      const json = await released;
      await (json === undefined ? route.continue() : route.fulfill({json}));
    },
    {times: 1},
  );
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

test('keeps the form and saves nothing until the check passes', async ({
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
  const word = page.getByRole('button', {name: 'Download Word file'});
  await word.click();
  await page.getByRole('button', {name: 'Download PDF'}).click();
  expect(writes).toStrictEqual([]);
  await answer();
  await expect(field).toHaveValue('Unsent');
  expect(writes).toStrictEqual([]);
  const download = page.waitForEvent('download');
  await word.click();
  await download;
});

test('keeps the gallery’s place and pictures, and starts no upload or deletion', async ({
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
  await remove.press('Enter');
  expect(await view(remove)).toStrictEqual(before);
  await chooseFile(page, {
    name: `${name} late.docx`,
    mimeType: '',
    buffer: wordPackage(`<w:p>${run(`${name} late {{Client}}`)}</w:p>`),
  });
  await answer();
  expect(writes).toStrictEqual([]);
  await expect(
    page
      .getByRole('listitem')
      .filter({has: page.getByRole('link', {name, exact: true})})
      .getByRole('progressbar', {includeHidden: true}),
  ).toHaveCount(0);
});

test('starts no restore or deletion for good, and keeps the question open', async ({
  page,
  browserName,
}) => {
  const name = `Return bin ${browserName}`;
  await start(page, name);
  await page.getByRole('button', {name: `Delete ${name}`}).click();
  await openBin(page);
  const restore = page.getByRole('button', {name: `Restore ${name}`});
  await expect(restore).toBeVisible();
  const writes = watchWrites(page);
  const first = await leaveAndReturn(page);
  await restore.click();
  await first();
  await page.getByRole('button', {name: `Delete for good: ${name}`}).click();
  const question = page.getByRole('alertdialog');
  const second = await leaveAndReturn(page);
  await question.getByRole('button', {name: 'Delete for good'}).click();
  await expect(question).toBeVisible();
  await second();
  await expect(question).toBeVisible();
  expect(writes).toStrictEqual([]);
});

const endings = [
  {
    name: 'another account of the same name',
    async change(page: Page, browser: Browser) {
      const other = await browser.newContext();
      const tab = await other.newPage();
      await tab.goto(new URL(page.url()).origin);
      await login(tab, 'other');
      await page.context().addCookies(await other.cookies());
      await other.close();
    },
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
  test(`clears or hides the answer on ${ending.name}`, async ({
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
  const answer = await leaveAndReturn(page);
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
});
