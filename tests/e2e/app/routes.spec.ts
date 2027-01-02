/* Checks page addresses, titles and when the browser asks for each page. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {openRecycleBin} from '../helpers/toolbar';
import {holdRequests, openPendingPreview} from '../helpers/hold-requests';
import {
  addDocument,
  addTemplates,
  test,
  thumbnailPath,
} from '../helpers/library';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {wordDocument} from '../helpers/word-file';

test('opens saved addresses with either ending and on reload', async ({
  page,
  request,
}) => {
  const id = await addDocument(request, 'Offer', wordDocument('{{client}}'));
  for (const [path, name] of [
    ['/', 'Templates'],
    ['/recycle-bin', 'Recycle bin'],
    ['/recycle-bin/', 'Recycle bin'],
    [`/templates/${id}/`, 'Offer'],
    [`/templates/${id}`, 'Offer'],
  ] as const) {
    const heading = page.getByRole('heading', {name, level: 1, exact: true});
    await page.goto(path);
    await expect(heading).toBeVisible();
    const banner = page.getByRole('banner', {includeHidden: true});
    const logo = banner.getByAltText('', {exact: true});
    await expect(logo).toBeVisible();
    const origin = await logo.evaluate(async (image: HTMLImageElement) => {
      await image.decode();
      return new URL(image.currentSrc).origin;
    });
    expect(origin).toBe(new URL(page.url()).origin);
    await page.reload();
    await expect(heading).toBeVisible();
  }
  await page.goto('/#/recycle-bin');
  await expect(
    page.getByRole('heading', {name: 'Templates', level: 1}),
  ).toBeVisible();
});

async function openBinWithSlowCode(page: Page) {
  const release = await holdRequests(page, /\/recycle-bin-[^/]+\.js$/u);
  const listed = page.waitForResponse('/api/recycle-bin');
  await openRecycleBin(page);
  await listed;
  await expect(page.getByText('Loading the recycle bin…')).toBeVisible();
  // The list goes stale while the code is still on its way.
  await page.clock.setFixedTime(new Date(Date.now() + 6000));
  release();
}

function recordApiPaths(page: Page) {
  const asked: string[] = [];
  page.on('request', (sent) => {
    const path = new URL(sent.url()).pathname;
    if (path.startsWith('/api/')) {
      asked.push(path);
    }
  });
  return asked;
}

test('preloads only code and asks once for each page', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  const asked = recordApiPaths(page);
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await expect(link).toBeVisible();
  await expect(page).toHaveTitle(app.appName);
  const code = page.waitForResponse(/\/form-page-[^/]+\.js$/u);
  await link.hover();
  await code;

  await expect
    .poll(() => asked)
    .toStrictEqual([
      '/api/session',
      '/api/templates',
      expect.stringMatching(thumbnailPath),
    ]);
  await openPendingPreview(page, () => link.click());
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expect(page).toHaveTitle(`Offer - ${app.appName}`);
  await page.getByRole('button', {name: 'Close'}).click();
  await expect(link).toBeFocused();
  await expect(page).toHaveTitle(app.appName);
  await openBinWithSlowCode(page);
  await expect(page.getByText('The recycle bin is empty.')).toBeVisible();
  await expect(page).toHaveTitle(`Recycle bin - ${app.appName}`);
  expect(asked).toStrictEqual([
    '/api/session',
    '/api/templates',
    expect.stringMatching(thumbnailPath),
    expect.stringMatching(/^\/api\/templates\/[^/]+\/preview$/u),
    expect.stringMatching(/^\/api\/templates\/[^/]+$/u),
    '/api/templates',
    '/api/recycle-bin',
  ]);
});

test('starts bin data before its code arrives and retries only on request', async ({
  page,
}) => {
  await page.goto('/');
  const release = await holdRequests(page, /\/recycle-bin-[^/]+\.js$/u);
  await page.route(
    '/api/recycle-bin',
    async (route) => route.fulfill({json: {templates: null}}),
    {times: 1},
  );
  const listed = page.waitForResponse('/api/recycle-bin');
  await openRecycleBin(page);
  await listed;
  await expect(page.getByText('Loading the recycle bin…')).toBeVisible();
  release();
  await expect(page.getByRole('alert')).toContainText(
    "Couldn't load the recycle bin",
  );
  await page.getByRole('button', {name: 'Try again'}).click();
  await expect(page.getByText('The recycle bin is empty.')).toBeVisible();
});

test.describe(() => {
  test.use(
    causesErrors(
      noAnswer,
      /Failed to fetch dynamically imported module: .*recycle-bin-/u,
    ),
  );
  test('reloads once if the bin code never arrives', async ({page}) => {
    let loads = 0;
    page.on('request', (sent) => {
      if (sent.isNavigationRequest()) {
        loads += 1;
      }
    });
    await page.route(/\/recycle-bin-[^/]+\.js$/u, async (route) =>
      route.abort(),
    );
    await page.goto('/recycle-bin');
    await expect(
      page.getByText(/Couldn't load the recycle bin/u),
    ).toBeVisible();
    await expect(
      page.getByText('Check that the app is running, then try again.'),
    ).toBeVisible();
    expect(loads).toBe(2);
  });
});

test.describe(() => {
  test.use(causesErrors(/Cannot format date/u));
  for (const path of ['/', '/recycle-bin']) {
    test(`keeps the app bar if drawing fails at ${path}`, async ({
      page,
      request,
    }) => {
      const id = await addDocument(
        request,
        'Offer',
        wordDocument('{{client}}'),
      );
      await request.delete(`/api/templates/${id}`);
      await addTemplates(request, 'Invoice');
      await page.addInitScript(() => {
        Object.defineProperty(Intl.DateTimeFormat.prototype, 'format', {
          get() {
            throw new Error('Cannot format date');
          },
        });
      });
      await page.goto(path);
      await expect(
        page.getByRole('heading', {name: 'Something went wrong'}),
      ).toBeVisible();
      await expect(page.getByRole('banner')).toBeVisible();
    });
  }
});

test('shows the bin title after discarding answers two steps back', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await page.goto('/recycle-bin');
  await page.getByRole('link', {name: 'Templates'}).click();
  await openPendingPreview(page, () =>
    page.getByRole('link', {name: 'Offer'}).click(),
  );
  await page.getByRole('button', {name: 'Use this template'}).click();
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');
  await expect(page).toHaveTitle(`Offer - ${app.appName}`);

  await page.evaluate(() => window.history.go(-2));
  await page.getByRole('button', {name: 'Discard answers'}).click();

  await expect(
    page.getByRole('heading', {name: 'Recycle bin', exact: true}),
  ).toBeVisible();
  await expect(page).toHaveTitle(`Recycle bin - ${app.appName}`);
});

test('opens the bin in a separate tab with a modified click', async ({
  page,
  context,
}) => {
  await page.goto('/');
  await page.getByRole('button', {name: 'More', exact: true}).click();
  const bin = page.getByRole('menuitem', {name: 'Recycle bin'});
  await expect(bin).toHaveAttribute('href', '/recycle-bin');
  const opened = context.waitForEvent('page');
  await bin.click({modifiers: ['ControlOrMeta']});
  const other = await opened;
  await expect(other.getByRole('heading', {level: 1})).toHaveText(
    'Recycle bin',
  );
  await expect(page).toHaveURL('/');
  await other.close();
});

test('returns to More and revisits the bin with browser history', async ({
  page,
}) => {
  await page.goto('/');
  await openRecycleBin(page);
  const heading = page.getByRole('heading', {level: 1, name: 'Recycle bin'});
  await expect(heading).toBeFocused();
  await page.goBack();
  await expect(
    page.getByRole('button', {name: 'More', exact: true}),
  ).toBeFocused();
  await page.goForward();
  await expect(heading).toBeFocused();
});
