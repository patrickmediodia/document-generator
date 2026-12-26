/* The accessibility scan that every state of the page must pass. */
import AxeBuilder from '@axe-core/playwright';
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

/** A dialog or message that still fades in has less contrast than it will. */
async function waitForMotion(page: Page) {
  await page.evaluate(async () => {
    const ending = document
      .getAnimations()
      // A spinner's never ends.
      .filter((one) => one.effect?.getTiming().iterations !== Infinity)
      // One that is called off has nothing left to wait for.
      .map(async (one) => one.finished.catch(() => undefined));
    await Promise.all(ending);
  });
}

export async function expectNoViolations(page: Page): Promise<void> {
  await waitForMotion(page);
  const scan = await new AxeBuilder({page})
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    // Fluent adds these hidden, focusable elements to manage focus. They
    // pass focus straight on, which axe cannot tell from a hidden control.
    .exclude('[data-tabster-dummy]')
    .analyze();
  expect(scan.violations).toStrictEqual([]);
}
