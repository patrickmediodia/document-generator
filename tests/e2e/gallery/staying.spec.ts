/* Checks that shown pages stay through a closing form and window switches. */
import {expect} from '@playwright/test';
import type {
  APIRequestContext,
  JSHandle,
  Locator,
  Page,
  Route,
} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addTemplates, test} from '../helpers/library';
import {picture} from '../helpers/picture';
import {servePreview} from '../helpers/preview-route';

function card(page: Page, name: string) {
  return page.getByRole('listitem', {includeHidden: true}).filter({
    has: page.getByRole('link', {name, exact: true, includeHidden: true}),
  });
}

/** The width of each card's canvas, which is 0 without a picture. */
async function widths(page: Page) {
  return page.evaluate(() =>
    [...document.querySelectorAll<HTMLCanvasElement>('li canvas')].map(
      (canvas) => canvas.width,
    ),
  );
}

async function expectDrawn(page: Page, count: number) {
  await expect
    .poll(async () => (await widths(page)).filter(Boolean).length)
    .toBe(count);
}

async function widthOf(item: Locator) {
  return item.evaluate((element) => element.querySelector('canvas')?.width);
}

/** Records each request for a first page or a preview. */
function recordRequests(page: Page) {
  const requests: string[] = [];
  page.on('request', (sent) => {
    const {pathname} = new URL(sent.url());
    if (/\/(?:thumbnail|preview)$/u.test(pathname)) {
      requests.push(pathname);
    }
  });
  return requests;
}

async function serve(
  page: Page,
  send: (route: Route) => Promise<void> = async (route) =>
    route.fulfill(picture),
) {
  await page.route('/api/templates/*/thumbnail', async (route) => {
    if (route.request().headers()['x-preview-check'] === undefined) {
      await send(route);
    } else {
      await route.fulfill({status: 204});
    }
  });
}

/** Lets the page report what it sees and draw what follows. */
async function settle(page: Page) {
  await page.evaluate(async () => {
    await new Promise<void>((resolve) => {
      const observer = new IntersectionObserver(() => {
        observer.disconnect();
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            resolve();
          });
        });
      });
      observer.observe(document.body);
    });
  });
}

/** Watches the pages drawn now, on each change and in each frame. */
async function watchPages(page: Page) {
  return page.evaluateHandle(() => {
    const pages = [...document.querySelectorAll('canvas')].filter(
      (canvas) => canvas.width > 0 && canvas.checkVisibility(),
    );
    const seen = {pages: pages.length, frames: 0, losses: 0};
    function look() {
      const lost = pages.some(
        (canvas) =>
          !canvas.isConnected ||
          canvas.width === 0 ||
          !canvas.checkVisibility(),
      );
      seen.losses += lost ? 1 : 0;
    }
    new MutationObserver(look).observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
    });
    function frame() {
      seen.frames += 1;
      look();
      requestAnimationFrame(frame);
    }
    frame();
    return seen;
  });
}

async function expectNoLoss(
  page: Page,
  watch: JSHandle<{pages: number; frames: number; losses: number}>,
  pages: number,
) {
  await settle(page);
  const seen = await watch.jsonValue();
  expect(seen.frames).toBeGreaterThan(1);
  expect({pages: seen.pages, losses: seen.losses}).toStrictEqual({
    pages,
    losses: 0,
  });
}

async function setHidden(page: Page, hidden: boolean) {
  await page.evaluate((isHidden) => {
    Object.defineProperty(document, 'hidden', {
      configurable: true,
      get: () => isHidden,
    });
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      get: () => (isHidden ? 'hidden' : 'visible'),
    });
    document.dispatchEvent(new Event('visibilitychange', {bubbles: true}));
  }, hidden);
}

async function switchAwayAndBack(page: Page) {
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await settle(page);
  await setHidden(page, true);
  await settle(page);
  await setHidden(page, false);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
}

async function movePage(page: Page, type: 'pagehide' | 'pageshow') {
  await page.evaluate((name) => {
    window.dispatchEvent(new PageTransitionEvent(name, {persisted: true}));
  }, type);
}

async function openForm(page: Page, name: string) {
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
  await expectForm(page, name);
}

async function expectGallery(page: Page) {
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page).toHaveURL('/');
}

const names = ['Offer', 'Invoice', 'Letter', 'Receipt'];

async function openGallery(page: Page, request: APIRequestContext) {
  await addTemplates(request, ...names);
  await servePreview(page);
  await serve(page);
  const requests = recordRequests(page);
  await page.goto('/');
  await expectDrawn(page, names.length);
  await settle(page);
  return requests;
}

const ways = [
  {
    way: 'its button',
    close: async (page: Page) =>
      page.getByRole('button', {name: 'Close', exact: true}).click(),
  },
  {way: 'Escape', close: async (page: Page) => page.keyboard.press('Escape')},
  {
    way: 'Back',
    close: async (page: Page) => {
      await page.goBack();
    },
  },
];

for (const {way, close} of ways) {
  test(`keeps every thumbnail when a form closes by ${way}`, async ({
    page,
    request,
  }) => {
    const requests = await openGallery(page, request);
    await openForm(page, 'Offer');
    const before = requests.length;
    const watch = await watchPages(page);
    await close(page);
    await expectGallery(page);
    await expectNoLoss(page, watch, names.length);
    expect(requests).toHaveLength(before);
  });
}

test('keeps thumbnails through a window switch and a hidden tab', async ({
  page,
  request,
}) => {
  const requests = await openGallery(page, request);
  const watch = await watchPages(page);
  await switchAwayAndBack(page);
  await expectNoLoss(page, watch, names.length);
  expect(requests).toHaveLength(names.length * 2);
});

test('keeps an open preview through a window switch and a hidden tab', async ({
  page,
  request,
}) => {
  const requests = await openGallery(page, request);
  await page.getByRole('link', {name: 'Offer', exact: true}).click();
  const reader = page.getByRole('region', {name: 'Preview'});
  await expect
    .poll(async () =>
      reader.evaluate((region) => region.querySelectorAll('canvas').length),
    )
    .toBe(2);
  await settle(page);
  const before = requests.length;
  const watch = await watchPages(page);
  await switchAwayAndBack(page);
  await expectNoLoss(page, watch, names.length + 2);
  await expect(reader).toContainText('First page');
  expect(requests).toHaveLength(before);
});

/** Serves every picture but the first one asked for, until it is let go. */
async function holdFirst(page: Page) {
  let path: string | undefined;
  let isHeld = true;
  await serve(page, async (route) => {
    const asked = new URL(route.request().url()).pathname;
    path ??= asked;
    if (!isHeld || asked !== path) {
      await route.fulfill(picture);
    }
  });
  return {
    path: () => path,
    release: () => {
      isHeld = false;
    },
  };
}

test('loads only the unfinished thumbnail when the form closes', async ({
  page,
  request,
}) => {
  await addTemplates(request, 'Offer', 'Invoice', 'Letter');
  await servePreview(page);
  const held = await holdFirst(page);
  const requests = recordRequests(page);
  await page.goto('/');
  await expectDrawn(page, 2);
  await openForm(page, 'Offer');
  await settle(page);
  const before = requests.length;
  const watch = await watchPages(page);
  await settle(page);
  expect(requests).toHaveLength(before);
  held.release();
  await page.keyboard.press('Escape');
  await expectGallery(page);
  await expectDrawn(page, 3);
  await expectNoLoss(page, watch, 2);
  expect(requests.slice(before)).toStrictEqual([held.path(), held.path()]);
});

test('loads a card that came near under the form, and drops one far away', async ({
  page,
  request,
}) => {
  const count = 12;
  await page.setViewportSize({width: 320, height: 568});
  await addTemplates(
    request,
    ...Array.from({length: count}, (_, index) => `Offer ${index}`),
  );
  await servePreview(page);
  await serve(page);
  const requests = recordRequests(page);
  await page.goto('/');
  const newest = card(page, `Offer ${count - 1}`);
  await expect.poll(async () => widthOf(newest)).toBeGreaterThan(0);
  await openForm(page, `Offer ${count - 1}`);
  const before = requests.length;
  await page.setViewportSize({width: 320, height: 4000});
  await settle(page);
  expect(requests).toHaveLength(before);
  await page.keyboard.press('Escape');
  await expectGallery(page);
  await expectDrawn(page, count);
  await page.setViewportSize({width: 320, height: 568});
  await card(page, 'Offer 0').scrollIntoViewIfNeeded();
  await expect.poll(async () => widthOf(newest)).toBe(0);
});

test('starts no thumbnail while the tab is hidden', async ({page, request}) => {
  await addTemplates(request, 'Offer', 'Invoice', 'Letter');
  await serve(page, async () => Promise.resolve());
  const requests = recordRequests(page);
  await page.goto('/');
  await expect.poll(() => requests.length).toBe(2);
  await setHidden(page, true);
  await settle(page);
  expect(requests).toHaveLength(2);
  await setHidden(page, false);
  await expect.poll(() => requests.length).toBe(4);
});

test('clears thumbnails on leaving under a form, and reloads them on return', async ({
  page,
  request,
}) => {
  await openGallery(page, request);
  await openForm(page, 'Offer');
  await movePage(page, 'pagehide');
  await expect.poll(async () => widths(page)).toStrictEqual([0, 0, 0, 0]);
  await movePage(page, 'pageshow');
  // A restored form is read anew, and stays open.
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');
  await expectGallery(page);
  await expectDrawn(page, names.length);
});
