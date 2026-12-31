/* Checks what a card shows while a first page arrives or fails. */
import {Buffer} from 'node:buffer';
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

const path = '/api/templates/*/thumbnail';
const paper = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAMAAAAECAIAAADETxJQAAAACXBIWXMAAArcAAAK3AEL85p7AAAAFUlEQVR4nGP4z8AAQQz//5+BIGwsAOYcHBh2+ZIrAAAAAElFTkSuQmCC',
  'base64',
);
const picture = {
  body: paper,
  contentType: 'image/png',
  headers: {etag: '"first"', 'content-length': String(paper.length)},
};

async function holdCheck(page: Page) {
  let checked = false;
  let release: () => void;
  const wait = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(path, async (route) => {
    const sent = route.request();
    expect(sent.headers()['x-thumbnail']).toBe('1');
    expect(sent.method()).toBe('GET');
    expect(sent.postData()).toBeNull();
    if (sent.headers()['x-preview-check'] === undefined) {
      await route.fulfill(picture);
    } else {
      expect(sent.headers()['x-preview-check']).toBe('"first"');
      checked = true;
      await wait;
      await route.fulfill({status: 204});
    }
  });
  return {checked: () => checked, release: () => release()};
}

async function position(card: Locator) {
  return card.evaluate((element) =>
    [element, ...element.querySelectorAll('a, button')].map((node) => {
      const {x, y, width, height} = node.getBoundingClientRect();
      return [x, y, width, height];
    }),
  );
}

async function imageOf(card: Locator) {
  return card.evaluate((element) => {
    const frame = element.querySelector('[aria-hidden="true"]');
    const canvas = frame?.querySelector('canvas');
    if (canvas && !canvas.hidden) {
      const context = canvas.getContext('2d');
      return [0, 3].map((y) =>
        Array.from(context?.getImageData(0, y, 1, 1).data ?? []),
      );
    }
    return frame?.querySelector('svg') ? 'icon' : 'empty';
  });
}

async function clearOfFocus(card: Locator) {
  const gap = await card.evaluate((element) => {
    const subject = element.querySelector(
      '[aria-hidden="true"] > :not([hidden])',
    );
    const focus = element.querySelector('button:focus-visible');
    if (!subject || !focus) {
      return 0;
    }
    return (
      focus.getBoundingClientRect().left - subject.getBoundingClientRect().right
    );
  });
  expect(gap).toBeGreaterThan(2);
}

async function checkTransition(card: Locator, release: () => void) {
  await expect(card.getByRole('progressbar')).toHaveCount(0);
  const link = card.getByRole('link', {name: 'Offer'});
  const info = card.getByRole('button', {name: /^Fingerprint /u});
  await link.press('Tab');
  await expect(info).toBeFocused();
  await clearOfFocus(card);
  const before = await position(card);
  const tree = await card.ariaSnapshot();
  expect(await imageOf(card)).toBe('empty');
  release();
  await expect
    .poll(async () => imageOf(card))
    .toStrictEqual([
      [255, 0, 0, 255],
      [255, 255, 204, 255],
    ]);
  await expect(info).toBeFocused();
  await clearOfFocus(card);
  expect(await card.ariaSnapshot()).toBe(tree);
  expect(await position(card)).toStrictEqual(before);
  await info.press('Escape');
  await info.press('Tab');
  await expect(card.getByRole('button', {name: 'Delete Offer'})).toBeFocused();
}

for (const width of [320, 1280]) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test(`keeps controls in place until a checked picture draws at ${width}px in ${colorScheme}`, async ({
      page,
      request,
    }) => {
      await page.setViewportSize({width, height: 720});
      await page.emulateMedia({colorScheme});
      await addTemplates(request, 'Offer');
      const gate = await holdCheck(page);
      await page.goto('/');
      const card = page.getByRole('listitem');
      const skeleton = card.getByRole('progressbar', {includeHidden: true});
      await expect(skeleton).toBeVisible();
      await expect.poll(gate.checked).toBe(true);
      await checkTransition(card, gate.release);
      await expect(skeleton).toHaveCount(0);
    });
  }
}

test('a slow picture waves and stops for reduced motion', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await page.route(path, () => undefined);
  await page.goto('/');
  const group = page
    .getByRole('listitem')
    .getByRole('progressbar', {includeHidden: true});
  await expect(group).toBeVisible();
  async function waves() {
    return group.evaluate((element) =>
      element
        .getAnimations({subtree: true})
        .map((wave) => wave.effect?.getTiming().duration),
    );
  }
  await expect.poll(waves).toStrictEqual([3000]);
  await page.emulateMedia({reducedMotion: 'reduce'});
  await expect.poll(waves).toStrictEqual([]);
});

function offer(page: Page, index: number) {
  return page.getByRole('listitem').filter({
    has: page.getByRole('link', {name: `Offer ${index}`, exact: true}),
  });
}

async function longList(page: Page) {
  const templates = Array.from({length: 30}, (_, index) => ({
    id: `00000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
    name: `Offer ${index}`,
    field_count: 1,
    uploaded_at: '2026-12-20T12:00:00Z',
    uploaded_by: null,
    may_delete: true,
    sha256: String(index).padStart(64, '0'),
  }));
  await page.route('/api/templates', async (route) =>
    route.fulfill({json: {templates}}),
  );
  await page.setViewportSize({width: 320, height: 568});
  return templates.map(({id}) => `/api/templates/${id}/thumbnail`);
}

test('limits work to two nearby cards, aborting on scroll and filter', async ({
  page,
}) => {
  const paths = await longList(page);
  const requests: string[] = [];
  const cancelled: string[] = [];
  page.on('requestfailed', (request) =>
    cancelled.push(new URL(request.url()).pathname),
  );
  await page.route(path, (route) => {
    requests.push(new URL(route.request().url()).pathname);
  });
  await page.goto('/');
  const cards = page.getByRole('listitem');
  await expect(cards).toHaveCount(paths.length);
  await expect.poll(() => requests.length).toBeGreaterThanOrEqual(2);
  await offer(page, 29).scrollIntoViewIfNeeded();
  await expect.poll(() => cancelled).toStrictEqual(paths.slice(0, 2));
  await expect.poll(() => requests).toHaveLength(4);
  expect(requests.slice(0, 2)).toStrictEqual(paths.slice(0, 2));
  const tops = await cards.evaluateAll((items) =>
    items.map((item) => item.getBoundingClientRect().bottom),
  );
  expect(requests.slice(2)).toStrictEqual(
    paths.filter((_, index) => Number(tops[index]) >= -300).slice(0, 2),
  );
  await page.getByRole('searchbox').fill('Other');
  await expect.poll(() => cancelled).toHaveLength(4);
  expect(requests).toHaveLength(4);
});

test.describe('generation', () => {
  test.use(causesErrors(errorStatus(409)));
  test('keeps the wave and retries a pending picture only on the first re-entry', async ({
    page,
  }) => {
    const paths = await longList(page);
    let attempts = 0;
    await page.route(path, async (route) => {
      if (new URL(route.request().url()).pathname === paths[0]) {
        attempts += 1;
      }
      await route.fulfill({
        status: 409,
        json: {code: 'preview_pending', message: 'Waiting'},
      });
    });
    await page.clock.install();
    await page.goto('/');
    const wave = offer(page, 0).getByRole('progressbar', {includeHidden: true});
    await expect.poll(() => attempts).toBe(1);
    await page.clock.fastForward(60000);
    await expect(wave).toBeVisible();
    expect(attempts).toBe(1);
    await offer(page, 29).scrollIntoViewIfNeeded();
    await expect(wave).toHaveCount(0);
    await offer(page, 0).scrollIntoViewIfNeeded();
    await expect.poll(() => attempts).toBe(2);
    await offer(page, 29).scrollIntoViewIfNeeded();
    await expect(wave).toHaveCount(0);
    await offer(page, 0).scrollIntoViewIfNeeded();
    await expect(wave).toBeVisible();
    await page.clock.fastForward(60000);
    expect(attempts).toBe(2);
  });
});

for (const failure of [401, 403, 404, 409, 'offline', 'decode'] as const) {
  test.describe(`failure ${failure}`, () => {
    if (typeof failure === 'number') {
      test.use(causesErrors(errorStatus(failure)));
    } else if (failure === 'offline') {
      test.use(causesErrors(noAnswer));
    }

    test('shows only the document icon after failure', async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'Offer');
      await page.route(path, async (route) => {
        if (failure === 'decode') {
          await route.fulfill({
            ...picture,
            body: Buffer.concat([
              paper.subarray(0, 24),
              Buffer.alloc(paper.length - 24),
            ]),
          });
        } else if (failure === 'offline') {
          await route.abort();
        } else {
          await route.fulfill({
            status: failure,
            json: {code: 'preview_unavailable', message: 'Unavailable'},
          });
        }
      });
      await page.goto('/');
      const card = page.getByRole('listitem');
      await expect.poll(async () => imageOf(card)).toBe('icon');
      await expect(
        card.getByRole('progressbar', {includeHidden: true}),
      ).toHaveCount(0);
      await card.getByRole('link', {name: 'Offer'}).press('Tab');
      await clearOfFocus(card);
      await card.getByRole('button', {name: /^Fingerprint /u}).press('Enter');
      await expect(page.getByRole('code')).toHaveText(/^[a-f0-9]{64}$/u);
    });
  });
}

test('clears a drawn page on blur and refuses a stale second check', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  let checked = false;
  await page.route(path, async (route) => {
    if (route.request().headers()['x-preview-check'] === undefined) {
      await route.fulfill(picture);
    } else {
      const status = checked ? 200 : 204;
      checked = true;
      await route.fulfill({status});
    }
  });
  await page.goto('/');
  const card = page.getByRole('listitem');
  await expect
    .poll(async () => imageOf(card))
    .toStrictEqual([
      [255, 0, 0, 255],
      [255, 255, 204, 255],
    ]);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  expect(
    await card.evaluate((node) => node.querySelector('canvas')?.width),
  ).toBe(0);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect.poll(async () => imageOf(card)).toBe('icon');
});

test('aborts a display check as soon as deletion starts', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  const gate = await holdCheck(page);
  await page.route('/api/templates/*', () => undefined);
  await page.goto('/');
  await expect.poll(gate.checked).toBe(true);
  const cancelled: string[] = [];
  page.on('requestfailed', (sent) => cancelled.push(sent.url()));
  await page.getByRole('button', {name: 'Delete Offer'}).click();
  await expect
    .poll(() => cancelled)
    .toStrictEqual([expect.stringMatching(/\/thumbnail$/u)]);
  gate.release();
  await expect(page.getByRole('button', {name: 'Delete Offer'})).toBeDisabled();
  expect(await imageOf(page.getByRole('listitem'))).toBe('empty');
});
