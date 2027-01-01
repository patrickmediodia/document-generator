/* Checks recovery and form access when the preview fails. */
import {expect} from '@playwright/test';
import type {APIRequestContext, Page, Route} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {test} from '../helpers/converter';
import {wordDocument} from '../helpers/word-file';
import {addDocument} from '../helpers/library';
import {causesErrors, noAnswer} from '../helpers/page-errors';
import {pdfResponse, servePreview} from '../helpers/preview-route';

const failure = 'Preview unavailable. You can still open the form.';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function recordEvents(page: Page, id: string) {
  const events: string[] = [];
  page.on('download', () => events.push('download'));
  page.on('frameattached', () => events.push('frame'));
  page.on('request', (sent) => {
    const url = new URL(sent.url());
    if (url.pathname.startsWith('/api/') && url.pathname !== '/api/session') {
      const call = `${sent.method()} ${url.pathname}${url.search}`;
      if (call === `GET /api/templates/${id}/preview`) {
        events.push(
          sent.headers()['x-preview-check'] === undefined ? 'read' : 'check',
        );
      } else if (call === `GET /api/templates/${id}/thumbnail`) {
        events.push('thumbnail');
      } else if (call === 'GET /api/templates') {
        events.push('list');
      } else if (call === `GET /api/templates/${id}`) {
        events.push('form');
      } else {
        events.push(call);
      }
    }
  });
  return events;
}

async function openGallery(page: Page) {
  await Promise.all([
    page.waitForResponse('/api/templates/*/thumbnail'),
    page.goto('/'),
  ]);
}

async function prepare(page: Page, request: APIRequestContext) {
  const id = await addDocument(request, 'Offer', wordDocument('To {{client}}'));
  return recordEvents(page, id);
}

test('retries a damaged PDF once and can use the form after failure', async ({
  page,
  request,
}) => {
  const events = await prepare(page, request);
  let attempts = 0;
  await servePreview(page, async (route) => {
    attempts += 1;
    await route.fulfill(
      pdfResponse(attempts === 2 ? undefined : '%PDF-1.4 damaged'),
    );
  });
  await openGallery(page);
  const link = page.getByRole('link', {name: 'Offer'});
  await link.click();
  await expect(page.getByRole('alert')).toHaveText(failure);
  await expect(page.getByRole('region', {name: 'Preview'})).toHaveCount(0);
  expect(attempts).toBe(1);
  await button(page, 'Try again').press('Enter');
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await expect(button(page, 'Close')).toBeFocused();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.keyboard.press('Escape');
  await link.click();
  await expect(page.getByRole('alert')).toHaveText(failure);
  await button(page, 'Use this template').click();
  await expectForm(page, 'Offer');
  expect(attempts).toBe(3);
  expect(events).toStrictEqual([
    'list',
    'thumbnail',
    'read',
    'read',
    'check',
    'read',
    'form',
  ]);
});

test('times out while loading the preview and never retries automatically', async ({
  page,
  request,
}) => {
  const events = await prepare(page, request);
  let attempts = 0;
  await page.route('**/preview', () => {
    attempts += 1;
  });
  await page.clock.install();
  await openGallery(page);
  await page.getByRole('link', {name: 'Offer'}).click();
  await expect.poll(() => attempts).toBe(1);
  await expect(page.getByText('Loading the preview…')).toBeVisible();
  await page.clock.fastForward(60_000);
  await expect(page.getByRole('alert')).toHaveText(failure);
  await page.clock.fastForward(120_000);
  await expect(button(page, 'Try again')).toBeVisible();
  expect(attempts).toBe(1);
  expect(events).toStrictEqual(['list', 'thumbnail', 'read']);
});

test.describe(() => {
  test.use(causesErrors(noAnswer));
  test('can select text after retrying a failed viewer stylesheet', async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width: 320, height: 568});
    const events = await prepare(page, request);
    await servePreview(page);
    await openGallery(page);
    await page.route('**/*.css', async (route) => route.abort(), {times: 1});
    await page.getByRole('link', {name: 'Offer'}).click();
    await expect(page.getByRole('alert')).toHaveText(failure);
    await button(page, 'Try again').press('Enter');
    const line = page
      .getByRole('region', {name: 'Preview'})
      .getByText('First page');
    await expect(line).toBeInViewport();
    await line.dblclick({position: {x: 4, y: 6}});
    expect(
      await page.evaluate(() => window.getSelection()?.toString().trim()),
    ).toBe('First');
    expect(events).toStrictEqual([
      'list',
      'thumbnail',
      'read',
      'read',
      'check',
    ]);
  });
});

async function expectNoPages(page: Page) {
  await expect(page.getByText('First page')).toHaveCount(0);
  expect(
    await page.evaluate(() => document.querySelectorAll('canvas').length),
  ).toBe(0);
}

async function expectCleared(page: Page) {
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expectNoPages(page);
}

test('closes on a failed display check without revealing the pages', async ({
  page,
  request,
}) => {
  const events = await prepare(page, request);
  await servePreview(page, undefined, async (route) =>
    route.fulfill({status: 200, body: 'Unexpected status'}),
  );
  await openGallery(page);
  const link = page.getByRole('link', {name: 'Offer'});
  const checked = page.waitForRequest(
    (sent) => sent.headers()['x-preview-check'] !== undefined,
  );
  await link.press('Enter');
  await checked;
  await expect(link).toBeFocused();
  await expectCleared(page);
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(events).toStrictEqual(['list', 'thumbnail', 'read', 'check']);
});

test('keeps a stored preview through blur and focus without a reload', async ({
  page,
  request,
  startConverter,
}) => {
  const converter = await startConverter('convert');
  const id = await addDocument(request, 'Offer', wordDocument('To {{client}}'));
  const path = `/api/templates/${id}/preview`;
  await expect
    .poll(
      async () =>
        (await request.get(path, {headers: {'X-Preview': '1'}})).status(),
      {timeout: 15_000},
    )
    .toBe(200);
  await converter.stop();
  const events = recordEvents(page, id);
  await openGallery(page);
  const link = page.getByRole('link', {name: 'Offer'});
  await expect(link).toBeVisible();
  expect(events).toStrictEqual(['list', 'thumbnail']);
  await link.press('Enter');
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  expect(events).toStrictEqual(['list', 'thumbnail', 'read', 'check']);
});

test.describe(() => {
  test.use(causesErrors(noAnswer));

  test('can open the form after losing the connection at display time', async ({
    page,
    request,
  }) => {
    const events = await prepare(page, request);
    await servePreview(page, undefined, async (route) => route.abort());
    await openGallery(page);
    await page.getByRole('link', {name: 'Offer'}).press('Enter');
    await expect(page.getByRole('alert')).toHaveText(failure);
    await expectNoPages(page);
    await expect(button(page, 'Try again')).toBeVisible();
    await button(page, 'Use this template').press('Enter');
    await expectForm(page, 'Offer');
    expect(events).toStrictEqual([
      'list',
      'thumbnail',
      'read',
      'check',
      'form',
    ]);
  });
});

async function holdFirstCheck(page: Page) {
  let pending: Route | undefined;
  await servePreview(page, undefined, async (route) => {
    if (pending) {
      await route.fulfill({status: 204});
    } else {
      pending = route;
    }
  });
  await openGallery(page);
  await page.getByRole('link', {name: 'Offer'}).press('Enter');
  await expect.poll(() => Boolean(pending)).toBe(true);
  return async () => pending?.fulfill({status: 204});
}

test('retries a timed out display check only with a fresh manual read', async ({
  page,
  request,
}) => {
  const events = await prepare(page, request);
  await page.clock.install();
  const finish = await holdFirstCheck(page);
  await page.clock.fastForward(60_000);
  await expect(page.getByRole('alert')).toHaveText(failure);
  await expect(button(page, 'Close')).toBeFocused();
  await finish();
  await page.clock.fastForward(120_000);
  await expectNoPages(page);
  expect(events).toStrictEqual(['list', 'thumbnail', 'read', 'check']);
  await button(page, 'Try again').press('Enter');
  await expect(page.getByRole('region', {name: 'Preview'})).toContainText(
    'First page',
  );
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(button(page, 'Close')).toBeFocused();
  expect(events).toStrictEqual([
    'list',
    'thumbnail',
    'read',
    'check',
    'read',
    'check',
  ]);
});

test('ignores a late display check after exit', async ({page, request}) => {
  const events = await prepare(page, request);
  const finish = await holdFirstCheck(page);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('link', {name: 'Offer'})).toBeFocused();
  await finish();
  await expectCleared(page);
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(events).toStrictEqual(['list', 'thumbnail', 'read', 'check']);
});
