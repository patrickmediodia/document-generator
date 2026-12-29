/* Checks page addresses, titles and when the browser asks for each page. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import app from '../../../frontend/src/app-name.json' with {type: 'json'};
import {holdRequests} from '../helpers/hold-requests';
import {addDocument, addTemplates, test} from '../helpers/library';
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
  await page.getByRole('link', {name: 'Recycle bin'}).click();
  await listed;
  await expect(page.getByText('Loading the recycle bin…')).toBeVisible();
  // The list goes stale while the code is still on its way.
  await page.clock.setFixedTime(new Date(Date.now() + 6000));
  release();
}

test('preloads only code and asks once for each page', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  const asked: string[] = [];
  page.on('request', (sent) => {
    const path = new URL(sent.url()).pathname;
    if (path.startsWith('/api/')) {
      asked.push(path);
    }
  });
  await page.goto('/');
  const link = page.getByRole('link', {name: 'Offer'});
  await expect(link).toBeVisible();
  await expect(page).toHaveTitle(app.appName);
  const code = page.waitForResponse(/\/form-page-[^/]+\.js$/u);
  await link.hover();
  await code;
  expect(asked).toStrictEqual(['/api/session', '/api/templates']);
  await link.click();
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
    expect.stringMatching(/^\/api\/templates\//u),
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
  await page.getByRole('link', {name: 'Recycle bin'}).click();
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
  await page.getByRole('link', {name: 'Offer'}).click();
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada');
  await expect(page).toHaveTitle(`Offer - ${app.appName}`);

  await page.evaluate(() => window.history.go(-2));
  await page.getByRole('button', {name: 'Discard answers'}).click();

  await expect(
    page.getByRole('heading', {name: 'Recycle bin', exact: true}),
  ).toBeVisible();
  await expect(page).toHaveTitle(`Recycle bin - ${app.appName}`);
});
