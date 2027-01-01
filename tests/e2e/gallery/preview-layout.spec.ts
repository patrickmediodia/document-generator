/* Checks that the preview shows its pages as paper on one gray area. */
import {Buffer} from 'node:buffer';
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {expectNoViolations} from '../helpers/axe';
import {addTemplates, test} from '../helpers/library';
import {previewPdf} from '../helpers/preview-pdf';
import {pdfResponse, servePreview} from '../helpers/preview-route';

// Headless Chromium hides scrollbars, which take room on many computers. Less
// motion shows the dialog at its full size at once, to be measured.
test.use({
  launchOptions: {ignoreDefaultArgs: ['--hide-scrollbars']},
  contextOptions: {reducedMotion: 'reduce'},
});

// The same file with only its first page listed, so that the offsets hold.
const onePage = Buffer.from(
  previewPdf
    .toString()
    .replace('2 /Kids [4 0 R 6 0 R]', '1 /Kids [4 0 R]      '),
);

async function openPreview(page: Page, body = previewPdf) {
  await servePreview(page, async (route) => route.fulfill(pdfResponse(body)));
  await page.goto('/');
  await page.getByRole('link', {name: 'Offer'}).click();
  await expect(
    page.getByRole('region', {name: 'Preview', exact: true}),
  ).toContainText('First page');
}

/** Measures the first two pages against the dialog and the scroll area. */
async function spaces(page: Page) {
  const reader = page.getByRole('region', {name: 'Preview', exact: true});
  return reader.evaluate((region) => {
    const dialog = region.closest('[role="dialog"]');
    const [sheet, next] = region.querySelectorAll('.page');
    if (!dialog || !sheet) {
      throw new Error('Missing dialog or page');
    }
    const first = sheet.getBoundingClientRect();
    const area = region.getBoundingClientRect();
    const outer = dialog.getBoundingClientRect();
    return {
      left: first.left - area.left,
      right: area.right - first.right,
      above: first.top - area.top,
      between: next && next.getBoundingClientRect().top - first.bottom,
      edges: [area.left - outer.left, outer.right - area.right],
      width: first.width,
      overflow: region.scrollWidth - region.clientWidth,
      scrolls: region.scrollHeight > region.clientHeight,
      dialogOverflow: dialog.scrollWidth - dialog.clientWidth,
      shadow: getComputedStyle(sheet).boxShadow,
    };
  });
}

async function expectPaper(page: Page) {
  const found = await spaces(page);
  expect(Math.abs(found.left - found.right)).toBeLessThanOrEqual(1);
  expect(found.above).toBeGreaterThanOrEqual(12);
  // The dialog's own border is 1 px.
  expect(found.edges).toStrictEqual([1, 1]);
  expect(found.overflow).toBe(0);
  expect(found.dialogOverflow).toBe(0);
  expect(found.shadow).not.toBe('none');
  return found;
}

// A 320 px window is also what 400% zoom leaves of a 1280 px one. At 390 px the
// page keeps 97% of the 336 px that it had beside a scrollbar.
for (const [width, least] of [
  [320, 0],
  [390, 326],
  [768, 0],
  [1440, 0],
] as const) {
  test(`centers the pages on the gray area at ${width}`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 800});
    await addTemplates(request, 'Offer');
    await openPreview(page);
    const found = await expectPaper(page);
    expect(found.between).toBeGreaterThanOrEqual(8);
    expect(found.width).toBeGreaterThanOrEqual(least);
  });
}

test('centers a single page that needs no scrollbar', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 768, height: 1400});
  await addTemplates(request, 'Offer');
  await openPreview(page, onePage);
  const found = await expectPaper(page);
  expect(found.scrolls).toBe(false);
});

// Fluent narrows the dialog's padding in a window this short, as at 400% zoom
// of a 1920 by 1080 one.
test('does not scroll the dialog sideways in a short window', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 480, height: 270});
  await addTemplates(request, 'Offer');
  await openPreview(page);
  expect((await spaces(page)).dialogOverflow).toBe(0);
});

/** Where in the first page the top of the view is, in px and as its share. */
async function place(page: Page) {
  const reader = page.getByRole('region', {name: 'Preview', exact: true});
  return reader.evaluate((region) => {
    const paper = region.querySelector('.page')?.getBoundingClientRect();
    const down = region.getBoundingClientRect().top - (paper?.top ?? 0);
    return {down, share: down / (paper?.height ?? 1), top: region.scrollTop};
  });
}

for (const width of [390, 1440]) {
  test(`keeps the place while zooming at ${width}`, async ({page, request}) => {
    await page.setViewportSize({width, height: 800});
    await addTemplates(request, 'Offer');
    await openPreview(page);
    const zoomIn = page.getByRole('button', {name: 'Zoom in'});
    const zoomOut = page.getByRole('button', {name: 'Zoom out'});
    await zoomOut.click();
    await zoomIn.click();
    expect((await place(page)).top).toBe(0);
    await page
      .getByRole('region', {name: 'Preview', exact: true})
      .evaluate((region) => region.scrollTo(0, 200));
    const before = await place(page);
    await zoomIn.click();
    const after = await place(page);
    const height = after.down / after.share;
    expect(Math.abs(after.down - before.share * height)).toBeLessThanOrEqual(2);
  });
}

// A window under 480 px wide has less space above the first page.
test('keeps the place when the window becomes narrow', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 1440, height: 800});
  await addTemplates(request, 'Offer');
  await openPreview(page);
  const reader = page.getByRole('region', {name: 'Preview', exact: true});
  await reader.evaluate((region) => region.scrollTo(0, 500));
  const {share} = await place(page);
  await page.setViewportSize({width: 390, height: 800});
  await expect
    .poll(async () => Math.abs((await place(page)).share - share))
    .toBeLessThan(0.005);
});

// With a short first page, the top of the view shows more of the second one.
test('stays at the top while zooming before a longer page', async ({
  page,
  request,
}) => {
  const short = previewPdf
    .toString()
    .replace('360 540', '360 100')
    .replace('32 480 Td', '32 040 Td');
  await page.setViewportSize({width: 1440, height: 800});
  await addTemplates(request, 'Offer');
  await openPreview(page, Buffer.from(short));
  await page.getByRole('button', {name: 'Zoom out'}).click();
  expect((await place(page)).top).toBeLessThan(4);
});

/** Scrolls as far as it goes both ways, and measures what stays cut off. */
async function cutOff(page: Page) {
  const reader = page.getByRole('region', {name: 'Preview', exact: true});
  return reader.evaluate((region) => {
    function edges() {
      const sheet = region.querySelector('.page');
      const area = region.getBoundingClientRect();
      const paper = sheet?.getBoundingClientRect() ?? area;
      const start = area.left + region.clientLeft;
      return [start - paper.left, paper.right - start - region.clientWidth];
    }
    region.scrollLeft = 0;
    const [left] = edges();
    region.scrollLeft = region.scrollWidth;
    const [, right] = edges();
    return {left, right, scrolls: region.scrollLeft > 0};
  });
}

for (const width of [320, 1440]) {
  test(`scrolls to both sides of a zoomed page at ${width}`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 800});
    await addTemplates(request, 'Offer');
    await openPreview(page);
    await page.getByRole('button', {name: 'Zoom in'}).click();
    const found = await cutOff(page);
    expect(found.scrolls).toBe(true);
    expect(found.left).toBeLessThanOrEqual(0);
    expect(found.right).toBeLessThanOrEqual(0);
  });
}

for (const colorScheme of ['light', 'dark'] as const) {
  test.describe(() => {
    test.use({colorScheme});
    test(`reads the line under the title in ${colorScheme}`, async ({
      page,
      request,
    }) => {
      await addTemplates(request, 'Offer');
      await openPreview(page);
      const line = page.getByText('Original template, before your answers', {
        exact: true,
      });
      await expect(line).toHaveCSS('font-size', '14px');
      // Includes the contrast of at least 4.5:1.
      await expectNoViolations(page);
    });
  });
}
