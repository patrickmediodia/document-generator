/* Checks that drawn pages stay while a form, a window or a search hides them. */
import {expect} from '@playwright/test';
import type {
  APIRequestContext,
  JSHandle,
  Locator,
  Page,
  Route,
} from '@playwright/test';

import {expectForm} from '../helpers/form-template';
import {addDocument, addTemplates, test} from '../helpers/library';
import {picture} from '../helpers/picture';
import {servePreview} from '../helpers/preview-route';
import {wordDocument} from '../helpers/word-file';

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

/** Watches that the pages drawn now stay whole, in each change and frame. */
async function watchPages(page: Page) {
  return page.evaluateHandle(async () => {
    const pages = [...document.querySelectorAll('canvas')].filter(
      (canvas) => canvas.width > 0 && canvas.checkVisibility(),
    );
    // A first picture may still be fading in.
    await Promise.all(
      pages
        .flatMap(
          (canvas) =>
            canvas.closest('li [aria-hidden]')?.getAnimations({
              subtree: true,
            }) ?? [],
        )
        .map(async (animation) => animation.finished),
    );
    /** Whether a card's picture that shows is faded or still covered. */
    function isVeiled(canvas: HTMLCanvasElement) {
      const cover = canvas.closest('li [aria-hidden]');
      return (
        cover !== null &&
        canvas.checkVisibility() &&
        (getComputedStyle(canvas).opacity !== '1' ||
          getComputedStyle(cover, '::before').opacity !== '0')
      );
    }
    const seen = {pages: pages.length, frames: 0, losses: 0};
    function look() {
      const lost = pages.some(
        (canvas) =>
          !canvas.isConnected ||
          canvas.width === 0 ||
          isVeiled(canvas) ||
          (!canvas.checkVisibility() && !canvas.closest('li[hidden]')),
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
  await expectForm(page, 'Offer');
  await page.keyboard.press('Escape');
  await expectGallery(page);
  await expectDrawn(page, names.length);
});

async function search(page: Page, text: string) {
  await page.getByRole('searchbox').fill(text);
  await settle(page);
}

/** How many controls of filtered-out cards can take focus. */
async function focusableHidden(page: Page) {
  return page.evaluate(
    () =>
      [...document.querySelectorAll<HTMLElement>('li[hidden] :is(a, button)')]
        .map((control) => {
          control.focus();
          return document.activeElement === control;
        })
        .filter(Boolean).length,
  );
}

test('keeps filtered-out thumbnails, out of reach, through a search', async ({
  page,
  request,
}) => {
  const requests = await openGallery(page, request);
  const watch = await watchPages(page);
  await search(page, 'Offer');
  await expect(page.getByRole('listitem')).toHaveCount(1);
  await expect(page.getByRole('status')).toHaveText('1 of 4 templates');
  await expect(page.getByRole('link', {name: 'Invoice'})).toHaveCount(0);
  expect(await focusableHidden(page)).toBe(0);
  await search(page, 'nothing');
  await expect(page.getByRole('listitem')).toHaveCount(0);
  await expect(page.getByRole('list')).toHaveCount(0);
  await expect(page.getByText('No templates match')).toBeVisible();
  await search(page, '');
  await expect(page.getByRole('listitem')).toHaveCount(names.length);
  await expectNoLoss(page, watch, names.length);
  expect(requests).toHaveLength(names.length * 2);
});

test('closes the fingerprint of a card that a search hides', async ({
  page,
  request,
}) => {
  await addTemplates(request, ...names);
  await page.goto('/');
  await page
    .getByRole('button', {name: /^Fingerprint .* of Invoice$/u})
    .click();
  const panel = card(page, 'Invoice').getByRole('group', {
    name: 'Fingerprint',
    includeHidden: true,
  });
  await expect(panel).toHaveCount(1);
  await search(page, 'Offer');
  await expect(panel).toHaveCount(0);
});

test('leaves no picture of a template that is deleted during a search', async ({
  page,
  request,
}) => {
  const gone = await addDocument(
    request,
    'Invoice',
    wordDocument('{{client}}'),
  );
  await addTemplates(request, 'Offer');
  await serve(page);
  await page.goto('/');
  await expectDrawn(page, 2);
  await search(page, 'Offer');
  await request.delete(`/api/templates/${gone}`);
  await setHidden(page, true);
  await setHidden(page, false);
  await expect(page.getByRole('status')).toHaveText('1 of 1 template');
  await expect.poll(async () => widths(page)).toHaveLength(1);
});

test('drops a picture whose card a search leaves far away', async ({
  page,
  request,
}) => {
  const count = 12;
  await page.setViewportSize({width: 320, height: 4000});
  await addTemplates(
    request,
    ...Array.from({length: count}, (_, index) => `Offer ${index}`),
  );
  await serve(page);
  await page.goto('/');
  await expectDrawn(page, count);
  await search(page, 'Offer 0');
  await page.setViewportSize({width: 320, height: 568});
  await search(page, '');
  const leftOutByFirstSearch = card(page, 'Offer 1');
  await expect.poll(async () => widthOf(leftOutByFirstSearch)).toBe(0);
});

/** Lists templates that the server does not hold, and draws them all. */
async function openListed(page: Page, listed: string[]) {
  const templates = listed.map((name, index) => ({
    id: `00000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
    name,
    field_count: 1,
    uploaded_at: '2026-12-20T12:00:00Z',
    uploaded_by: null,
    may_delete: true,
    sha256: String(index).padStart(64, '0'),
  }));
  await page.route('/api/templates', async (route) =>
    route.fulfill({json: {templates}}),
  );
  await serve(page);
  await page.setViewportSize({width: 1280, height: 5000});
  const requests = recordRequests(page);
  await page.goto('/');
  await expectDrawn(page, listed.length);
  return {
    requests,
    paths: templates.map(({id}) => `/api/templates/${id}/thumbnail`),
  };
}

test('keeps so many hidden pictures, those of the first cards first', async ({
  page,
}) => {
  const {requests, paths} = await openListed(
    page,
    Array.from({length: 80}, (_, index) => `Offer ${index}`),
  );
  await search(page, 'nothing');
  await expectDrawn(page, 50);
  const before = requests.length;
  await search(page, '');
  await expectDrawn(page, 80);
  expect(new Set(requests.slice(before))).toStrictEqual(
    new Set(paths.slice(50)),
  );
});

test('keeps a returning picture as another is hidden', async ({page}) => {
  const {requests} = await openListed(page, [
    'Alpha',
    'Beta',
    ...Array.from({length: 49}, (_, index) => `Filler ${index}`),
  ]);
  await search(page, 'Alpha');
  const before = requests.length;
  await search(page, 'Beta');
  await expectDrawn(page, 51);
  expect(requests).toHaveLength(before);
});
