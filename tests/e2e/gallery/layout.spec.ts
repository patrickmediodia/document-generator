/* Checks the library layout across screen sizes and template names. */
import {expect} from '@playwright/test';
import type {APIRequestContext, Page, Route} from '@playwright/test';

import {openRecycleBin} from '../helpers/toolbar';
import {wordUpload} from '../helpers/files';
import {addTemplates, test} from '../helpers/library';
import {causesErrors, errorStatus, noAnswer} from '../helpers/page-errors';

// 250 characters and ".docx" make the longest file name the API takes.
const longestName = 'Supercalifragilistic_agreement_'.repeat(9).slice(0, 250);
/** Text that leaves the window, or a box that hides what overflows it. */
async function textPastTheEdge(page: Page) {
  return page.evaluate(() => {
    // Where the window, or a box that hides overflow, cuts the element off.
    function visibleEdge(element: Element | null) {
      let edge = document.documentElement.clientWidth;
      for (let box = element; box; box = box.parentElement) {
        if (box !== document.body && box !== document.documentElement) {
          if (getComputedStyle(box).overflowX !== 'visible') {
            edge = Math.min(edge, box.getBoundingClientRect().right);
          }
        }
      }
      return edge;
    }
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
    );
    const past: string[] = [];
    while (walker.nextNode()) {
      const text = walker.currentNode;
      const words = text.textContent?.trimEnd() ?? '';
      const range = document.createRange();
      range.setStart(text, 0);
      range.setEnd(text, words.length);
      const edge = visibleEdge(text.parentElement);
      if ([...range.getClientRects()].some(({right}) => right > edge + 1)) {
        past.push(words.slice(0, 40));
      }
    }
    return past;
  });
}

/** Nothing scrolls sideways, and every heading shows all of its text. */
async function expectNothingClipped(page: Page) {
  const overflow = await page.evaluate(() => {
    const root = document.documentElement;
    return root.scrollWidth - root.clientWidth;
  });
  // An open dialog locks scrolling, which can leave this below zero.
  expect(overflow).toBeLessThanOrEqual(0);
  const clipped = await page.getByRole('heading').evaluateAll((headings) =>
    headings.flatMap((heading) => {
      // The heading and everything around it, up to the page.
      const boxes = [heading];
      for (let box = heading.parentElement; box; box = box.parentElement) {
        boxes.push(box);
      }
      const {right} = heading.getBoundingClientRect();
      const isCut =
        right > document.documentElement.clientWidth ||
        boxes.some(
          (box) =>
            box !== document.documentElement &&
            box !== document.body &&
            getComputedStyle(box).overflow !== 'visible' &&
            (box.scrollWidth > box.clientWidth ||
              box.scrollHeight > box.clientHeight),
        ) ||
        heading.scrollWidth > heading.clientWidth + 1;
      return isCut ? [heading.textContent] : [];
    }),
  );
  expect(clipped).toStrictEqual([]);
  expect(await textPastTheEdge(page)).toStrictEqual([]);
}

// Names of 230 characters.
const longNames = {
  'without spaces': 'Supercalifragilistic_agreement_'.repeat(9).slice(0, 230),
  'with spaces': `${'Supplier agreement renewal '.repeat(9).slice(0, 229)}x`,
};

interface Invented {
  id: string;
  name: string;
  uploaded_at: string;
  sha256: string;
}

function isList(body: unknown): body is {templates: unknown[]} {
  return (
    typeof body === 'object' &&
    body !== null &&
    'templates' in body &&
    Array.isArray(body.templates)
  );
}

/**
 * Adds these to the list that the app sends, which the page asks for after every
 * upload. Without them, the list would take away the card under test.
 */
async function listInvented(page: Page, invented: readonly Invented[]) {
  await page.route('/api/templates', async (route) => {
    const response = await route.fetch();
    const body: unknown = await response.json();
    if (!isList(body)) {
      throw new Error('The app sent no list of templates.');
    }
    const added = invented.map((template) => ({...template, field_count: 0}));
    await route.fulfill({json: {templates: [...body.templates, ...added]}});
  });
}

/** Uploads a file and leaves the request open, to be answered later. */
async function startUpload(page: Page, name: string) {
  let hold: ((route: Route) => void) | undefined;
  const held = new Promise<Route>((resolve) => {
    hold = resolve;
  });
  await page.route('/api/templates?*', (route) => hold?.(route), {times: 1});
  await page.getByLabel('Word file').setInputFiles(wordUpload(`${name}.docx`));
  return held;
}

async function expectRefusalToFit(page: Page, name: string) {
  const upload = await startUpload(page, name);
  // Catch overflow before Fluent measures the bar and wraps the message.
  const firstOverflow = await page.evaluateHandle(() => {
    const overflow: number[] = [];
    const observer = new MutationObserver(() => {
      if (document.body.textContent.includes('Try again')) {
        const root = document.documentElement;
        overflow.push(root.scrollWidth - root.clientWidth);
        observer.disconnect();
      }
    });
    observer.observe(document.body, {childList: true, subtree: true});
    return overflow;
  });
  await upload.fulfill({
    status: 503,
    json: {code: 'server_busy', message: `Busy with ${name}.`},
  });
  const retry = page.getByRole('button', {name: 'Try again'});
  await expect(retry).toBeVisible();
  expect(await firstOverflow.jsonValue()).toStrictEqual([0]);
  await expectNothingClipped(page);
  await expect(retry).toBeInViewport({ratio: 1});
  await expect(page.getByRole('button', {name: 'Dismiss'})).toBeInViewport({
    ratio: 1,
  });
}

async function expectUploadStatesToFit(
  page: Page,
  name: string,
  invented: Invented[],
) {
  const first = await startUpload(page, name);
  await expect(page.getByRole('progressbar')).toBeVisible();
  await expectNothingClipped(page);
  // An answer made here, because this one needs a notice that shows the name.
  const created = {
    id: '00000000-0000-4000-8000-000000000001',
    name,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: '2026-12-20T12:00:00Z',
    sha256: 'b832002d'.repeat(8),
  };
  invented.push(created);
  await first.fulfill({
    status: 201,
    json: {
      ...created,
      fields: [],
      notices: [{code: 'malformed_marker', message: `Left as it is: ${name}`}],
    },
  });
  await expect(page.getByText('Left as it is')).toBeVisible();
  await expectNothingClipped(page);

  await expectRefusalToFit(page, name);

  const third = await startUpload(page, name);
  await third.abort();
  await expect(
    page.getByText('The template may have been saved.'),
  ).toBeVisible();
  await expectNothingClipped(page);
}

/** The message about a stored file, and the dialog with the whole hash. */
async function expectStoredStatesToFit(
  page: Page,
  name: string,
  invented: Invented[],
) {
  const stored = {
    id: '00000000-0000-4000-8000-000000000002',
    name,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: '2026-12-20T12:00:00Z',
    sha256: 'feedc0de'.repeat(8),
  };
  invented.push(stored);
  const upload = await startUpload(page, name);
  await upload.fulfill({
    status: 200,
    json: {...stored, fields: [], notices: []},
  });
  await expect(
    page.getByText('This template is already here.', {exact: true}),
  ).toBeVisible();
  await expectNothingClipped(page);

  await page
    .getByRole('button', {name: `Fingerprint feedc0de of ${name}`})
    .click();
  const panel = page.getByRole('group', {name: 'Fingerprint'});
  await expect(panel).toBeVisible();
  await expectNothingClipped(page);
  await panel.getByRole('button', {name: 'Hide fingerprint'}).click();
  await expect(panel).toBeHidden();
}

async function expectDeleteStatesToFit(
  page: Page,
  request: APIRequestContext,
  name: string,
) {
  await addTemplates(request, name);
  await page.reload();
  await page.getByRole('button', {name: `Delete ${name}`}).click();
  await expect(page.getByRole('button', {name: 'Undo'})).toBeVisible();
  await expectNothingClipped(page);
  await page.getByRole('searchbox').fill(name);
  await expect(page.getByText('No templates match')).toBeVisible();
  await expectNothingClipped(page);
}

test.describe(() => {
  test.use(causesErrors(errorStatus(503), noAnswer));

  for (const colorScheme of ['light', 'dark'] as const) {
    for (const width of [320, 1280]) {
      for (const [kind, name] of Object.entries(longNames)) {
        test(`fits a long name ${kind} everywhere at ${width}px in ${colorScheme}`, async ({
          page,
          request,
        }) => {
          await addTemplates(request, 'Invoice');
          await page.setViewportSize({width, height: 800});
          await page.emulateMedia({colorScheme});
          const invented: Invented[] = [];
          await listInvented(page, invented);
          await page.goto('/');
          await expect(
            page.getByRole('heading', {name: 'Invoice'}),
          ).toBeVisible();

          await expectUploadStatesToFit(page, name, invented);
          await expectStoredStatesToFit(page, name, invented);
          // The real template of this name takes their place.
          invented.length = 0;
          await expectDeleteStatesToFit(page, request, name);
        });
      }
    }
  }
});

test.describe(() => {
  test.use(causesErrors(errorStatus(503)));

  test('keeps the question of the bin usable on a short screen', async ({
    page,
    request,
  }) => {
    const name = longNames['without spaces'];
    await addTemplates(request, name);
    await page.setViewportSize({width: 320, height: 480});
    await page.goto('/');
    await page.getByRole('button', {name: `Delete ${name}`}).click();
    await expect(page.getByRole('button', {name: 'Undo'})).toBeVisible();
    await page.route('/api/recycle-bin/*', (route) =>
      route.fulfill({
        status: 503,
        json: {code: 'storage_unavailable', message: 'The store is offline.'},
      }),
    );
    await openRecycleBin(page);
    await page.getByRole('button', {name: `Delete for good: ${name}`}).click();
    const dialog = page.getByRole('alertdialog');
    const confirm = dialog.getByRole('button', {name: 'Delete for good'});

    // Scrolls even if only an edge of the button is off the screen.
    await confirm.evaluate((button) => button.scrollIntoView());
    await expect(confirm).toBeInViewport({ratio: 1});
    await confirm.click();

    await expect(dialog.getByText('The store is offline.')).toBeInViewport({
      ratio: 1,
    });
    // Trying again takes no scrolling.
    await expect(confirm).toBeInViewport({ratio: 1});
  });
});

const sizes = [
  {width: 320, columns: 1},
  {width: 390, columns: 1},
  {width: 768, columns: 2},
  {width: 1280, columns: 4},
  {width: 1440, columns: 5},
];

for (const colorScheme of ['light', 'dark'] as const) {
  for (const {width, columns} of sizes) {
    test(`lays out at ${width}px in ${colorScheme}`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'A', 'B', 'C', 'D', 'E', longestName);
      await page.setViewportSize({width, height: 800});
      await page.emulateMedia({colorScheme});
      await page.goto('/');

      await expect(
        page.getByRole('heading', {name: longestName}),
      ).toBeVisible();
      await expect(page.getByRole('main')).toHaveCSS('max-width', '1344px');
      const lefts = await page
        .getByRole('listitem')
        .evaluateAll((items) =>
          items.map((item) => item.getBoundingClientRect().left),
        );
      expect(new Set(lefts).size).toBe(columns);
      await expectNothingClipped(page);

      await page.getByRole('searchbox').fill(longestName.repeat(2));
      await expect(page.getByRole('heading', {level: 2})).toContainText(
        'No templates match',
      );
      await expectNothingClipped(page);
    });
  }
}

test.describe('at 200% zoom', () => {
  // Zooming a 1280 by 800 window halves what fits in it.
  test.use({viewport: {width: 640, height: 400}, deviceScaleFactor: 2});

  test('cuts nothing off and keeps the dialog buttons in view', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Invoice', longestName);
    await page.goto('/');
    await expect(page.getByRole('heading', {name: longestName})).toBeVisible();
    await expectNothingClipped(page);

    await page.getByRole('button', {name: 'Delete Invoice'}).click();
    await expect(page.getByRole('button', {name: 'Undo'})).toBeVisible();
    await expectNothingClipped(page);
    await openRecycleBin(page);
    await page.getByRole('button', {name: 'Delete for good: Invoice'}).click();
    const dialog = page.getByRole('alertdialog');
    await expect(dialog).toBeVisible();
    await expectNothingClipped(page);
    for (const name of ['Cancel', 'Delete for good']) {
      await expect(dialog.getByRole('button', {name})).toBeInViewport({
        ratio: 1,
      });
    }
  });
});

async function useToolbarByTouch(page: Page) {
  const more = page.getByRole('button', {name: 'More', exact: true});
  const view = page.getByRole('button', {name: 'View, Gallery'});
  for (const trigger of [view, more]) {
    await trigger.tap();
    const menu = page.getByRole('menu');
    await expect(menu).toBeInViewport({ratio: 1});
    await expectNothingClipped(page);
    await page.getByRole('heading', {level: 1}).tap();
    await expect(menu).toBeHidden();
  }
  await more.tap();
  await page.getByRole('menuitem', {name: 'Recycle bin'}).tap();
  await page.getByRole('link', {name: 'Templates'}).tap();
  await expect(more).toBeFocused();
  await view.tap();
  await page.getByRole('menuitemradio', {name: 'Table'}).tap();
}

test.describe('touch', () => {
  test.use({hasTouch: true});
  for (const width of [320, 1280]) {
    test(`reaches row actions with a long name at ${width}px`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, longestName);
      await page.setViewportSize({width, height: 720});
      await page.goto('/');
      await useToolbarByTouch(page);
      const table = page.getByRole('table');
      await expect(table.getByRole('link')).toHaveText(longestName);
      await expectNothingClipped(page);
      await table.getByRole('button', {name: /^Fingerprint /u}).tap();
      await page.getByRole('button', {name: 'Close'}).tap();
      await table.getByRole('button', {name: /^Delete /u}).tap();
      await page.getByRole('button', {name: 'Undo'}).tap();
      await expect(table.getByRole('link')).toBeFocused();
    });
  }
});
