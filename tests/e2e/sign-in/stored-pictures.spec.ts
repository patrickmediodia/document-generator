/* Checks that members see stored pictures, and lose them with the session. */
import {expect} from '@playwright/test';
import type {BrowserContext, Locator, Page, Route} from '@playwright/test';

import {holdAnswer} from '../helpers/hold-requests';
import {passTime} from '../helpers/page-time';
import {errorStatus} from '../helpers/page-errors';
import {
  leaveThumbnailsUnanswered,
  templateId,
  test,
  upload,
} from '../helpers/pictured-uploads';
import {
  login,
  signInAtDex,
  signOutElsewhere,
  switchDexAccount,
} from '../helpers/sign-in';

const thumbnails = '**/api/templates/*/thumbnail';
const storedFiles = /\/api\/templates\/[^/]+\/(?:preview|thumbnail)$/u;
const unavailable = 'Preview unavailable. You can still open the form.';
const pastAllBusyWaits = {timeout: 15_000};

function refusedWith(status: number) {
  return {
    expectedErrors: async (
      {browserName}: {browserName: string},
      use: (errors: RegExp[]) => Promise<void>,
    ) => {
      await use(browserName === 'chromium' ? [errorStatus(status)] : []);
    },
  };
}

function cardOf(page: Page, name: string) {
  return page.getByRole('listitem').filter({
    has: page.getByRole('link', {name, exact: true}),
  });
}

async function pictureShownBy(card: Locator) {
  return card.evaluate((item) => {
    const frame = item.querySelector('[aria-hidden="true"]');
    if (frame?.querySelector('canvas:not([hidden])')) {
      return 'picture';
    }
    return frame?.querySelector(':scope > svg') ? 'icon' : 'nothing';
  });
}

async function drawnCanvases(page: Page) {
  return page.evaluate(
    () => document.querySelectorAll('canvas:not([hidden])').length,
  );
}

async function visibleCanvases(page: Page) {
  return page.evaluate(
    () =>
      [...document.querySelectorAll('canvas')].filter((canvas) =>
        canvas.checkVisibility(),
      ).length,
  );
}

async function canvasesIn(scope: Locator) {
  return scope.evaluate((node) => node.querySelectorAll('canvas').length);
}

async function expectPicture(card: Locator) {
  await card.scrollIntoViewIfNeeded();
  await expect.poll(async () => pictureShownBy(card)).toBe('picture');
}

function countSaves(page: Page) {
  const counts = {submissions: 0, downloads: 0, saved: 0};
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname;
    if (path.endsWith('/documents')) {
      counts.submissions += 1;
    } else if (path.startsWith('/api/downloads/')) {
      counts.downloads += 1;
    }
  });
  page.on('download', () => {
    counts.saved += 1;
  });
  return counts;
}

async function expectPages(page: Page) {
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await dialog.getByRole('button', {name: 'Close'}).press('Enter');
  await expect(dialog).toHaveCount(0);
}

async function uploadPair(page: Page, suffix: string) {
  const names = {drawn: `Drawn ${suffix}`, held: `Held ${suffix}`};
  await page.goto('/');
  await login(page, 'member');
  await upload(page, names.held);
  await upload(page, names.drawn);
  return names;
}

test('shows a member another person’s stored pictures and pages, and saves nothing', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  const {drawn: first, held: second} = await uploadPair(
    page,
    `pictures ${browserName}`,
  );
  const other = await browser.newPage({
    baseURL: baseURL ?? '',
    viewport: {width: 320, height: 568},
  });
  const counts = countSaves(other);
  await other.goto('/');
  await login(other, 'other');
  await expectPicture(cardOf(other, second));
  await expectPicture(cardOf(other, first));
  const link = other.getByRole('link', {name: first, exact: true});
  await link.click();
  await expectPages(other);
  await expect(link).toBeFocused();
  await link.press('Enter');
  await expectPages(other);
  await expect(link).toBeFocused();
  expect(counts).toStrictEqual({submissions: 0, downloads: 0, saved: 0});
  await other.close();
});

async function stopStoredFiles(page: Page) {
  await page.route(storedFiles, () => undefined);
  return async () => page.unroute(storedFiles);
}

async function expectBlankGallery(page: Page) {
  await expect(page.getByRole('button', {name: 'Upload'})).toBeEnabled();
  await expect.poll(async () => drawnCanvases(page)).toBe(0);
}

interface Ending {
  name: string;
  end: (page: Page, context: BrowserContext) => Promise<void>;
  expectEnded: (page: Page) => Promise<void>;
  signInAgain: (page: Page) => Promise<void>;
}

async function expectWelcome(page: Page) {
  await expect(page.getByRole('link', {name: /Sign in/u})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Templates'})).toHaveCount(0);
  await expect.poll(async () => drawnCanvases(page)).toBe(0);
}

const endings: readonly Ending[] = [
  {
    name: 'expiry',
    async end(page, context) {
      await context.clearCookies();
      await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    },
    expectEnded: expectWelcome,
    async signInAgain(page) {
      await login(page, 'member');
    },
  },
  {
    name: 'sign-out in another tab',
    async end(_page, context) {
      await signOutElsewhere(context);
    },
    expectEnded: expectWelcome,
    async signInAgain(page) {
      await page.context().clearCookies({domain: '127.0.0.1'});
      await login(page, 'member');
    },
  },
  {
    name: 'a namesake’s sign-in',
    async end(page) {
      await signInAtDex(await switchDexAccount(page), 'other');
    },
    expectEnded: expectBlankGallery,
    async signInAgain(page) {
      await signInAtDex(await switchDexAccount(page), 'member');
    },
  },
];

async function openPreviewAndSwitchAway(page: Page, name: string) {
  await page.goto('/');
  await login(page, 'member');
  await upload(page, name);
  await page.goto('/');
  await expectPicture(cardOf(page, name));
  await page.getByRole('link', {name, exact: true}).click();
  const pages = page.getByRole('dialog').getByRole('region', {name: 'Preview'});
  await expect(pages).toContainText('First page');
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect(pages).toContainText('First page');
  expect(await drawnCanvases(page)).toBeGreaterThan(0);
}

test('keeps pictures in a window left behind, and covers them when the check on return fails', async ({
  page,
  browserName,
}) => {
  await openPreviewAndSwitchAway(page, `Left ${browserName}`);
  await page.route(
    '/api/session',
    async (route) => {
      await route.fulfill({json: {}});
    },
    {times: 1},
  );
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('button', {name: 'Check again'})).toBeFocused();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByText('First page')).toBeHidden();
  await expect.poll(async () => visibleCanvases(page)).toBe(0);
});

test('clears pictures in a window left behind on a sign-out in another tab', async ({
  page,
  context,
  browserName,
}) => {
  await openPreviewAndSwitchAway(page, `Signed out ${browserName}`);
  await signOutElsewhere(context);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expectWelcome(page);
});

async function signInElsewhere(page: Page, account: string) {
  const checked = page.waitForResponse('/api/session');
  await signInAtDex(await switchDexAccount(page), account);
  await (await checked).finished();
}

test('keeps an open preview and its focus through a sign-in to the same account, and a return', async ({
  page,
  browserName,
}) => {
  await openPreviewAndSwitchAway(page, `Same ${browserName}`);
  const dialog = page.getByRole('dialog');
  const close = dialog.getByRole('button', {name: 'Close'});
  await close.focus();
  const kept = await dialog.elementHandle();
  await signInElsewhere(page, 'member');
  await expect(close).toBeFocused();
  const checked = page.waitForResponse('/api/session');
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await (await checked).finished();
  await expect(close).toBeFocused();
  await expect(dialog.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  expect(await kept.evaluate((node) => node.isConnected)).toBe(true);
  expect(await drawnCanvases(page)).toBeGreaterThan(0);
});

test('clears a window left behind and opens it for another account, without focus', async ({
  page,
  browserName,
}) => {
  await openPreviewAndSwitchAway(page, `Another ${browserName}`);
  const dialog = page.getByRole('dialog');
  const replaced = await dialog.elementHandle();
  await signInElsewhere(page, 'other');
  await expect
    .poll(async () => replaced.evaluate((node) => node.isConnected))
    .toBe(false);
  await expect(page.getByRole('heading', {name: 'Templates'})).toBeVisible();
});

async function saveWordFileOnce(page: Page, name: string) {
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
  await page.getByRole('textbox', {name: 'Client'}).fill('Unsent');
  const saved = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await saved;
}

async function holdStoredFiles(page: Page, drawn: string, held: string) {
  const id = await templateId(page, held);
  const thumbnail = await holdAnswer(page, `**/templates/${id}/thumbnail`);
  await page.goto('/');
  await expectPicture(cardOf(page, drawn));
  await cardOf(page, held).scrollIntoViewIfNeeded();
  expect((await thumbnail.answer).status).toBe(200);
  const preview = await holdAnswer(page, `**/templates/${id}/preview`);
  await page.getByRole('link', {name: held, exact: true}).click();
  expect((await preview.answer).status).toBe(200);
  await expect(page.getByRole('dialog')).toBeVisible();
  return [thumbnail, preview];
}

async function timeToDrawALateAnswer(page: Page) {
  await passTime(page, 500);
}

async function expectNothingLate(page: Page, ending: Ending) {
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await ending.expectEnded(page);
  await timeToDrawALateAnswer(page);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await ending.expectEnded(page);
}

for (const ending of endings) {
  test.describe(`after ${ending.name}`, () => {
    test('draws no late answer and starts afresh without a save', async ({
      page,
      context,
      browserName,
    }) => {
      const {drawn, held} = await uploadPair(
        page,
        `${ending.name} ${browserName}`,
      );
      const counts = countSaves(page);
      await saveWordFileOnce(page, drawn);
      const answers = await holdStoredFiles(page, drawn, held);
      const resume = await stopStoredFiles(page);
      await ending.end(page, context);
      await expect(page.getByRole('dialog')).toHaveCount(0);
      await ending.expectEnded(page);
      await Promise.all(answers.map(async (answer) => answer.release()));
      await expectNothingLate(page, ending);
      await resume();
      const requested = page.waitForRequest(thumbnails);
      await ending.signInAgain(page);
      await requested;
      await expect(page).toHaveURL('/');
      await expectPicture(cardOf(page, held));
      await expect(page.getByRole('dialog')).toHaveCount(0);
      expect(counts).toStrictEqual({submissions: 1, downloads: 1, saved: 1});
    });
  });
}

async function busy(route: Route) {
  await route.fulfill({
    status: 503,
    json: {code: 'server_busy', message: 'Too many at once.'},
  });
}

async function refuseThumbnail(
  page: Page,
  name: string,
  {times, part}: {times: number; part: 'file' | 'check'},
) {
  const id = await templateId(page, name);
  const sent: string[] = [];
  await page.route(`**/templates/${id}/thumbnail`, async (route) => {
    const checks = route.request().headers()['x-preview-check'] !== undefined;
    sent.push(checks ? 'check' : 'file');
    if (
      sent.at(-1) === part &&
      sent.filter((kind) => kind === part).length <= times
    ) {
      await busy(route);
    } else {
      await route.continue();
    }
  });
  return sent;
}

async function refusePreviewChecks(page: Page, times: number) {
  const sent: string[] = [];
  await page.route('**/api/templates/*/preview', async (route) => {
    const checks = route.request().headers()['x-preview-check'] !== undefined;
    sent.push(checks ? 'check' : 'file');
    if (checks && sent.filter((kind) => kind === 'check').length <= times) {
      await busy(route);
    } else {
      await route.continue();
    }
  });
  return sent;
}

test.describe('a busy server', () => {
  test.use(refusedWith(503));

  for (const [part, requests] of [
    ['file', ['file', 'file', 'check']],
    ['check', ['file', 'check', 'file', 'check']],
  ] as const) {
    test(`gets the picture on a retry after a busy ${part}`, async ({
      page,
      browserName,
    }) => {
      const name = `Busy ${part} once ${browserName}`;
      await page.goto('/');
      await login(page, 'member');
      await upload(page, name);
      const sent = await refuseThumbnail(page, name, {times: 1, part});
      await page.reload();
      await expectPicture(cardOf(page, name));
      expect(sent).toStrictEqual(requests);
    });
  }

  test('keeps loading through three retries and then shows the icon', async ({
    page,
    browserName,
  }) => {
    const name = `Busy always ${browserName}`;
    await page.goto('/');
    await login(page, 'member');
    await upload(page, name);
    const sent = await refuseThumbnail(page, name, {
      times: Infinity,
      part: 'file',
    });
    await page.reload();
    const card = cardOf(page, name);
    await card.scrollIntoViewIfNeeded();
    await expect.poll(() => sent.length).toBe(2);
    await expect(
      card.getByRole('progressbar', {includeHidden: true}),
    ).toHaveCount(1);
    await expect
      .poll(async () => pictureShownBy(card), pastAllBusyWaits)
      .toBe('icon');
    expect(sent).toStrictEqual(['file', 'file', 'file', 'file']);
  });

  test('offers to try again when the preview’s display check is busy', async ({
    page,
    browserName,
  }) => {
    const name = `Busy preview ${browserName}`;
    await page.goto('/');
    await login(page, 'member');
    await upload(page, name);
    const sent = await refusePreviewChecks(page, 2);
    await page.getByRole('link', {name, exact: true}).press('Enter');
    const dialog = page.getByRole('dialog');
    const retry = dialog.getByRole('button', {name: 'Try again'});
    const pages = dialog.getByRole('region', {name: 'Preview'});
    await expect(dialog.getByRole('alert')).toHaveText(unavailable);
    await expect(pages).toHaveCount(0);
    expect(await canvasesIn(dialog)).toBe(0);
    await retry.click();
    await expect.poll(() => sent.length).toBe(4);
    await expect(dialog.getByRole('alert')).toHaveText(unavailable);
    await dialog.getByRole('button', {name: 'Close'}).press('Shift+Tab');
    await expect(retry).toBeFocused();
    await retry.press('Enter');
    await expect(pages).toContainText('First page');
    expect(sent).toStrictEqual([
      'file',
      'check',
      'file',
      'check',
      'file',
      'check',
    ]);
  });
});

async function refuseChecks(
  page: Page,
  file: 'preview' | 'thumbnail',
  {status, code}: {status: number; code: string},
) {
  await page.route(`**/api/templates/*/${file}`, async (route) => {
    if (route.request().headers()['x-preview-check'] === undefined) {
      await route.continue();
    } else {
      await route.fulfill({status, json: {code, message: 'Refused.'}});
    }
  });
}

async function expectAfterRefusal(page: Page, status: number) {
  if (status === 401) {
    await expectWelcome(page);
  } else {
    await expect(page.getByRole('button', {name: 'Upload'})).toBeEnabled();
  }
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByRole('button', {name: 'Try again'})).toHaveCount(0);
}

async function expectIconUnlessEnded(page: Page, name: string, status: number) {
  if (status !== 401) {
    const card = cardOf(page, name);
    await card.scrollIntoViewIfNeeded();
    await expect.poll(async () => pictureShownBy(card)).toBe('icon');
  }
}

for (const refusal of [
  {status: 401, code: 'sign_in_required'},
  {status: 403, code: 'request_not_allowed'},
  {status: 409, code: 'preview_unavailable'},
] as const) {
  const {status} = refusal;

  test.describe(`a display check that answers ${status}`, () => {
    test.use(refusedWith(status));

    test('closes the preview and offers no retry', async ({
      page,
      browserName,
    }) => {
      const name = `Preview refused ${status} ${browserName}`;
      await page.goto('/');
      await login(page, 'member');
      await upload(page, name);
      await leaveThumbnailsUnanswered(page);
      await refuseChecks(page, 'preview', refusal);
      const checked = page.waitForResponse(/\/preview$/u);
      await page.reload();
      await page.getByRole('link', {name, exact: true}).click();
      await checked;
      await expectAfterRefusal(page, status);
    });

    test('draws no thumbnail', async ({page, browserName}) => {
      const name = `Thumbnail refused ${status} ${browserName}`;
      await page.goto('/');
      await login(page, 'member');
      await upload(page, name);
      await refuseChecks(page, 'thumbnail', refusal);
      await page.reload();
      await expectIconUnlessEnded(page, name, status);
      await expectAfterRefusal(page, status);
      await expect.poll(async () => drawnCanvases(page)).toBe(0);
    });
  });
}
