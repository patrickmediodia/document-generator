/* Checks what a card shows while a first page arrives or fails. */
import {Buffer} from 'node:buffer';
import {expect} from '@playwright/test';
import type {Locator, Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {expectForm} from '../helpers/form-template';
import {paper, picture} from '../helpers/picture';
import {servePreview} from '../helpers/preview-route';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

const path = '/api/templates/*/thumbnail';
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

/** The page is uncovered, at once or by its cover fading out. */
async function expectPageMotion(card: Locator, duration: string) {
  async function motion() {
    return card.evaluate((element) => {
      const canvas = element.querySelector('canvas');
      if (!canvas?.parentElement || canvas.hidden) {
        return undefined;
      }
      const cover = getComputedStyle(canvas.parentElement, '::before');
      return {
        duration: cover.transitionDuration,
        delay: cover.transitionDelay,
        opacity: cover.opacity,
      };
    });
  }
  await expect
    .poll(motion)
    .toStrictEqual({duration, delay: '0s', opacity: '0'});
}

async function expectFocusClear(card: Locator) {
  const focus = card.getByRole('button', {name: /^Fingerprint /u});
  expect(
    await focus.evaluate((button) => button.matches(':focus-visible')),
  ).toBe(true);
  await expect(focus).toHaveCSS('box-shadow', /inset/u);
  await focus.click({trial: true});
  const clearance = await card.evaluate((item) => {
    const info = item
      .querySelector('button:focus-visible')
      ?.getBoundingClientRect();
    const text = item.querySelector('h2')?.parentElement;
    const remove = item.querySelector('button[aria-label="Delete Offer"]');
    const icon = item.querySelector('[aria-hidden="true"] > svg');
    if (!info || !text || !remove) {
      throw new Error('Missing card controls');
    }
    return [text, remove, ...(icon ? [icon] : [])].map((node) => {
      const rect = node.getBoundingClientRect();
      return Math.max(info.left - rect.right, rect.top - info.bottom);
    });
  });
  expect(Math.min(...clearance)).toBeGreaterThan(2);
}

async function expectIconSurface(card: Locator, overlaps: boolean) {
  const info = card.getByRole('button', {name: /^Fingerprint /u});
  const surface = await info.evaluate((button) => {
    const icon = button.querySelector('svg')?.parentElement;
    if (!icon) {
      throw new Error('Missing fingerprint icon');
    }
    return {
      opaque: getComputedStyle(icon).backgroundColor.startsWith('rgb('),
      icon: icon.getBoundingClientRect().width,
      target: button.getBoundingClientRect().width,
    };
  });
  expect(surface.opaque).toBe(overlaps);
  expect(surface.icon).toBeLessThan(surface.target);
  expect(surface.target).toBe(32);
}

async function checkPaper(card: Locator, inset: number) {
  const crop = await card.evaluate(async (element) => {
    const page = element.querySelector('canvas');
    const frame = page
      ?.closest('[aria-hidden="true"]')
      ?.getBoundingClientRect();
    if (!page || !frame) {
      throw new Error('Missing thumbnail');
    }
    const visible = await new Promise<DOMRectReadOnly>((resolve) => {
      const observer = new IntersectionObserver(([entry]) => {
        if (entry) {
          observer.disconnect();
          resolve(entry.intersectionRect);
        }
      });
      observer.observe(page);
    });
    const box = page.getBoundingClientRect();
    return {
      top: visible.top - frame.top,
      left: visible.left - frame.left,
      right: frame.right - visible.right,
      height: visible.height,
      ratio: box.width / box.height,
      start: visible.top - box.top,
      x: visible.left + 10,
      y: visible.top + 10,
    };
  });
  expect(crop.left).toBeCloseTo(inset, 0);
  expect(crop.right).toBeCloseTo(inset, 0);
  expect(crop.top).toBe(inset);
  expect(crop.start).toBe(0);
  expect(crop.ratio).toBeCloseTo(3 / 4);
  expect(crop.height).toBeCloseTo(inset === 8 ? 112 : (56 * 4) / 3, 0);
  await card.page().mouse.click(crop.x, crop.y);
  await expect(
    card.page().getByRole('dialog', {name: 'Preview of Offer'}),
  ).toBeVisible();
}

async function checkTransition(card: Locator, release: () => void) {
  await expect(card.getByRole('progressbar')).toHaveCount(0);
  const link = card.getByRole('link', {name: 'Offer'});
  const info = card.getByRole('button', {name: /^Fingerprint /u});
  await link.press('Tab');
  await expect(info).toBeFocused();
  await expectFocusClear(card);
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
  await expectPageMotion(card, '0.15s');
  await expect(info).toBeFocused();
  await expectFocusClear(card);
  expect(await card.ariaSnapshot()).toBe(tree);
  expect(await position(card)).toStrictEqual(before);
  await info.press('Escape');
  await info.press('Tab');
  await expect(card.getByRole('button', {name: 'Delete Offer'})).toBeFocused();
}

for (const width of [320, 479, 480, 1280]) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test(`keeps controls in place until a checked picture draws at ${width}px in ${colorScheme}`, async ({
      page,
      request,
    }) => {
      await page.setViewportSize({width, height: 720});
      await page.emulateMedia({colorScheme});
      await addTemplates(request, 'Offer');
      await servePreview(page);
      const gate = await holdCheck(page);
      await page.goto('/');
      const card = page.getByRole('listitem');
      const skeleton = card.getByRole('progressbar', {includeHidden: true});
      await expect(skeleton).toBeVisible();
      await expect.poll(gate.checked).toBe(true);
      await checkTransition(card, gate.release);
      await expect(skeleton).toHaveCount(0);
      await page.mouse.move(0, 0);
      await expectIconSurface(card, width >= 480);
      await checkPaper(card, width < 480 ? 4 : 8);
    });
  }
}

test('a slow picture waves and stops for reduced motion', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  const gate = await holdCheck(page);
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
  gate.release();
  const card = page.getByRole('listitem');
  await expectPageMotion(card, '0s');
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

async function expectStaticPlaceholder(distant: Locator) {
  const placeholder = await distant.evaluate((element) => {
    const frame = element.querySelector('[aria-hidden="true"]');
    if (!frame) {
      throw new Error('Missing thumbnail frame');
    }
    const style = getComputedStyle(frame, '::before');
    return {
      filled: style.backgroundColor.startsWith('rgb('),
      width: style.width,
      animations: frame.getAnimations({subtree: true}).length,
    };
  });
  expect(placeholder).toStrictEqual({
    filled: true,
    width: '56px',
    animations: 0,
  });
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
  const distant = offer(page, 29);
  await expectStaticPlaceholder(distant);
  await distant.scrollIntoViewIfNeeded();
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
  test('fetches a fresh page on re-entry after a pending display check', async ({
    page,
  }) => {
    const paths = await longList(page);
    const checks: (string | undefined)[] = [];
    await page.route(path, async (route) => {
      const sent = route.request();
      const tag = sent.headers()['x-preview-check'];
      if (new URL(sent.url()).pathname === paths[0]) {
        checks.push(tag);
        if (checks.length === 2) {
          await route.fulfill({
            status: 409,
            json: {code: 'preview_pending', message: 'Waiting'},
          });
          return;
        }
      }
      await route.fulfill(tag === undefined ? picture : {status: 204});
    });
    await page.clock.install();
    await page.goto('/');
    const card = offer(page, 0);
    const wave = card.getByRole('progressbar', {includeHidden: true});
    await expect.poll(() => checks).toStrictEqual([undefined, '"first"']);
    await page.clock.fastForward(60000);
    await expect(wave).toBeVisible();
    expect(await imageOf(card)).toBe('empty');
    expect(checks).toHaveLength(2);
    await offer(page, 29).scrollIntoViewIfNeeded();
    await expect(wave).toHaveCount(0);
    await card.scrollIntoViewIfNeeded();
    await expect
      .poll(async () => imageOf(card))
      .toStrictEqual([
        [255, 0, 0, 255],
        [255, 255, 204, 255],
      ]);
    expect(checks).toStrictEqual([undefined, '"first"', undefined, '"first"']);
  });

  test('asks again for a pending picture when the form closes', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Offer');
    await servePreview(page);
    let attempts = 0;
    await page.route(path, async (route) => {
      if (route.request().headers()['x-preview-check'] !== undefined) {
        await route.fulfill({status: 204});
        return;
      }
      attempts += 1;
      await route.fulfill(
        attempts === 1
          ? {
              status: 409,
              json: {code: 'preview_pending', message: 'Waiting'},
            }
          : picture,
      );
    });
    await page.goto('/');
    await expect.poll(() => attempts).toBe(1);
    await page.getByRole('link', {name: 'Offer'}).click();
    await page.getByRole('button', {name: 'Use this template'}).click();
    await expectForm(page, 'Offer');
    await page.keyboard.press('Escape');
    await expect
      .poll(async () => imageOf(page.getByRole('listitem')))
      .toStrictEqual([
        [255, 0, 0, 255],
        [255, 255, 204, 255],
      ]);
    expect(attempts).toBe(2);
  });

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
      await expectFocusClear(card);
      await card.getByRole('button', {name: /^Fingerprint /u}).press('Enter');
      await expect(page.getByRole('code')).toHaveText(/^[a-f0-9]{64}$/u);
    });
  });
}

test('keeps a checked page behind the form through blur and return', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer');
  await servePreview(page);
  const checks: (string | undefined)[] = [];
  await page.route(path, async (route) => {
    const tag = route.request().headers()['x-preview-check'];
    checks.push(tag);
    await route.fulfill(tag === undefined ? picture : {status: 204});
  });
  await page.goto('/');
  const card = page.getByRole('listitem', {includeHidden: true}).filter({
    hasText: 'Offer',
  });
  const pixels = [
    [255, 0, 0, 255],
    [255, 255, 204, 255],
  ];
  await expect.poll(async () => imageOf(card)).toStrictEqual(pixels);
  await page.getByRole('link', {name: 'Offer'}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expectForm(page, 'Offer');
  expect(await imageOf(card)).toStrictEqual(pixels);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  expect(await imageOf(card)).toStrictEqual(pixels);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(await imageOf(card)).toStrictEqual(pixels);
  expect(checks).toStrictEqual([undefined, '"first"']);
});

test('clears a drawn page on leaving and refuses a stale second check', async ({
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
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  expect(
    await card.evaluate((node) => node.querySelector('canvas')?.width),
  ).toBe(0);
  await page.evaluate(() => window.dispatchEvent(new Event('pageshow')));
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
