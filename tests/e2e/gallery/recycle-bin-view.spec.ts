/* What a person sees and can press after deleting and restoring. */
import {expect} from '@playwright/test';
import type {APIRequestContext, Page} from '@playwright/test';

import {addDocument, addTemplates, test} from '../helpers/library';
import {waitForMotion} from '../helpers/motion';
import {causesErrors, errorStatus} from '../helpers/page-errors';
import {wordDocument} from '../helpers/word-file';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function message(page: Page) {
  return page.getByRole('group');
}

/** Numbered names, the newest and so the first one shown last. */
function numbered(count: number) {
  return Array.from({length: count}, (_, at) => `Form ${at + 1}`);
}

async function add(request: APIRequestContext, name: string, text = name) {
  return addDocument(request, name, wordDocument(`${text}: {{client}}.`));
}

async function addBinned(request: APIRequestContext, name: string) {
  const id = await add(request, name);
  await request.delete(`/api/templates/${id}`);
  return id;
}

/** Makes the server refuse what matches, with a reason. */
async function refuse(page: Page, path: string, method: string) {
  await page.route(path, async (route) => {
    if (route.request().method() === method) {
      await route.fulfill({
        status: 503,
        json: {code: 'server_busy', message: 'The store is busy.'},
      });
    } else {
      await route.fallback();
    }
  });
}

test('opens no form on the second click of a double click', async ({
  page,
  request,
}) => {
  await addTemplates(request, ...numbered(8));
  await page.goto('/');
  const box = await button(page, 'Delete Form 8').boundingBox();
  const [x, y] = [(box?.x ?? 0) + 16, (box?.y ?? 0) + 16];

  await page.mouse.click(x, y);
  // The message has moved the cards under the pointer.
  await expect(message(page)).toBeVisible();
  await waitForMotion(page);
  await page.mouse.down({clickCount: 2});
  await page.mouse.up({clickCount: 2});

  await expect(button(page, 'Undo')).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(new URL(page.url()).hash).toBe('');
});

test.describe(() => {
  test.use(causesErrors(errorStatus(503)));

  test('brings the news of a failed deletion into view', async ({
    page,
    request,
  }) => {
    await addTemplates(request, ...numbered(16));
    await page.setViewportSize({width: 390, height: 700});
    await refuse(page, '/api/templates/*', 'DELETE');
    await page.goto('/');

    await button(page, 'Delete Form 1').click();

    await expect(message(page)).toContainText('The store is busy.');
    await expect(message(page)).toBeInViewport({ratio: 1});
    await expect(button(page, 'Delete Form 1')).toBeFocused();
  });

  test('brings the news of a failed restore into view', async ({
    page,
    request,
  }) => {
    for (const name of numbered(12)) {
      await addBinned(request, name);
    }
    await page.setViewportSize({width: 320, height: 568});
    await refuse(page, '/api/recycle-bin/*/restore', 'POST');
    await page.goto('/#/recycle-bin');

    await button(page, 'Restore Form 1').click();

    await expect(message(page)).toContainText('The store is busy.');
    await expect(message(page)).toBeInViewport({ratio: 1});
  });
});

test('keeps the new name of a restored template in view', async ({
  page,
  request,
}) => {
  await addBinned(request, 'Contract');
  await add(request, 'Contract', 'Newer');
  for (const name of numbered(12)) {
    await addBinned(request, name);
  }
  await page.setViewportSize({width: 320, height: 568});
  await page.goto('/#/recycle-bin');

  await button(page, 'Restore Contract').click();

  await expect(message(page)).toContainText('Contract (2)');
  await expect(message(page)).toBeInViewport({ratio: 1});
  await expect(message(page)).toBeFocused();
});

// Long, and with no space to wrap at.
const longName = `${'Employment_contract_'.repeat(2)}Manila_office_2026`;

for (const width of [320, 390]) {
  test.describe(() => {
    test.use(causesErrors(errorStatus(404)));
    // eslint-disable-next-line playwright/no-skipped-test -- Only one engine.
    test.skip(
      ({browserName}) => browserName === 'firefox',
      'Firefox does not log an answer with an error status.',
    );

    test(`keeps the form's buttons on a ${width}px screen`, async ({
      page,
      request,
    }) => {
      const id = await add(request, longName);
      await page.setViewportSize({width, height: 700});
      await page.goto(`/#/templates/${id}`);
      await page.getByRole('textbox', {name: 'Client'}).fill('Ada');
      const download = page.waitForEvent('download');
      await button(page, 'Download Word file').click();
      await download;
      await expect(button(page, 'Dismiss')).toBeInViewport({ratio: 1});

      await request.delete(`/api/templates/${id}`);
      await add(request, longName, 'Newer');
      await button(page, 'Download Word file').click();

      await expect(button(page, 'Restore old')).toBeInViewport({ratio: 1});
      await expect(
        page.getByRole('link', {name: 'Open current'}),
      ).toBeInViewport({ratio: 1});
      await expect(button(page, 'Dismiss')).toBeInViewport({ratio: 1});
    });
  });
}

test('gives each row of the bin an edge in forced colors', async ({
  page,
  request,
}) => {
  await addBinned(request, 'Invoice');
  await page.emulateMedia({forcedColors: 'active'});
  await page.goto('/#/recycle-bin');

  await expect(page.getByRole('listitem')).toHaveCSS('outline-style', 'solid');
});
