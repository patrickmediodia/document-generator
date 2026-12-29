/* The movement after a card leaves or comes back, in the running app. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';
import {libraryMessage} from '../helpers/library-message';
import {waitForMotion} from '../helpers/motion';

/** What the page itself has set in motion, without Fluent's CSS transitions. */
async function movements(page: Page) {
  return page.evaluate(() =>
    document
      .getAnimations()
      .filter((one) => one.constructor.name === 'Animation')
      .map((one) => {
        const {delay, duration} = one.effect?.getTiming() ?? {};
        return (delay ?? 0) + Number(duration);
      }),
  );
}

/** Stops every movement at its start, so that no check depends on time. */
async function holdStill(page: Page) {
  const devtools = await page.context().newCDPSession(page);
  await devtools.send('Animation.enable');
  await devtools.send('Animation.setPlaybackRate', {playbackRate: 0});
}

function link(page: Page, name: string) {
  return page.getByRole('link', {name, exact: true});
}

async function open(page: Page) {
  await page.goto('/');
  await expect(link(page, 'Invoice')).toBeVisible();
  await holdStill(page);
}

async function deleteInvoice(page: Page) {
  await page.getByRole('button', {name: 'Delete Invoice'}).press('Enter');
  await expect(libraryMessage(page)).toContainText('is in the recycle bin.');
}

test('waits for no movement to end', async ({page, request}) => {
  await addTemplates(request, 'Offer', 'Invoice');
  await open(page);
  const card = await link(page, 'Invoice').boundingBox();

  await deleteInvoice(page);

  await expect(libraryMessage(page)).toBeFocused();
  // All of it ends within half a second.
  const ends = await movements(page);
  expect(ends.length).toBeGreaterThan(0);
  expect(Math.max(...ends)).toBeLessThanOrEqual(500);
  // What is left to fade takes no click.
  const hit = await page.evaluate(
    ([x, y]) => document.elementFromPoint(x, y)?.closest('[inert]') ?? null,
    [(card?.x ?? 0) + 1, (card?.y ?? 0) + 1] as const,
  );
  expect(hit).toBeNull();
  // Playwright waits for a still button, and this one never moves.
  await page.getByRole('button', {name: 'Undo'}).click();
  await expect(link(page, 'Invoice')).toBeFocused();
  // The picture is gone, so each card says its number of fields once.
  await expect(page.getByText('2 fields')).toHaveCount(2);
});

/**
 * Holds every movement at this time, and gives the cards that are seen there
 * and whose "Delete" button a click would miss.
 */
async function missedButtons(page: Page, time: number) {
  return page
    .getByRole('button', {name: /^Delete /u})
    .evaluateAll((buttons, at) => {
      for (const one of document.getAnimations()) {
        if (one.constructor.name === 'Animation') {
          one.currentTime = at;
        }
      }
      return buttons
        .filter((button) => {
          const card = button.closest('li');
          if (!card || Number(getComputedStyle(card).opacity) < 0.5) {
            return false;
          }
          const {x, y, width, height} = button.getBoundingClientRect();
          const hit = document.elementFromPoint(x + width / 2, y + height / 2);
          // Nothing is found outside the window.
          return hit !== null && !button.contains(hit);
        })
        .map((button) => button.getAttribute('aria-label'));
    }, time);
}

// Four cards in a row, so that one changes rows each way. One card in a row,
// and more of them than fit.
for (const [width, height] of [
  [1280, 720],
  [390, 844],
  [320, 720],
] as const) {
  test(`gives each click to the card that is seen there at ${width} px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height});
    const names = Array.from({length: 7}, (_, index) => `Form ${index + 1}`);
    await addTemplates(request, ...names, 'Invoice');
    await open(page);

    await deleteInvoice(page);

    // At the start, and when the card that fades in can first be clicked.
    expect(await missedButtons(page, 0)).toStrictEqual([]);
    expect(await missedButtons(page, 220)).toStrictEqual([]);
    await page.getByRole('button', {name: 'Undo'}).click();
    await expect(link(page, 'Invoice')).toBeFocused();
    expect(await missedButtons(page, 0)).toStrictEqual([]);
    expect(await missedButtons(page, 220)).toStrictEqual([]);
  });
}

test('takes its picture away when it has faded', async ({page, request}) => {
  await addTemplates(request, 'Offer', 'Invoice');
  await page.goto('/');

  await deleteInvoice(page);
  await waitForMotion(page);

  // The picture would say the number of fields a second time.
  await expect(page.getByText('2 fields')).toHaveCount(1);
});

test.describe(() => {
  test.use({contextOptions: {reducedMotion: 'reduce'}});

  test('moves nothing when less motion is asked for', async ({
    page,
    request,
  }) => {
    await addTemplates(request, 'Offer', 'Invoice');
    await open(page);

    await deleteInvoice(page);
    expect(await movements(page)).toStrictEqual([]);
    await page.getByRole('button', {name: 'Undo'}).click();

    await expect(link(page, 'Invoice')).toBeFocused();
    expect(await movements(page)).toStrictEqual([]);
  });
});
