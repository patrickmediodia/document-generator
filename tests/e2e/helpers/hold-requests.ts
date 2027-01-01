/* Holds matching browser requests until the test releases them. */
import type {Page} from '@playwright/test';

export async function holdRequests(
  page: Page,
  path: string | RegExp,
): Promise<() => void> {
  let letGo: () => void;
  const held = new Promise<void>((resolve) => {
    letGo = resolve;
  });
  await page.route(path, async (route) => {
    await held;
    await route.continue();
  });
  return () => letGo();
}

/** Open a card without a converter, leaving its preview pending until exit. */
export async function openPendingPreview(
  page: Page,
  activate: () => Promise<void>,
): Promise<void> {
  const pdf = '/api/templates/*/preview';
  await page.route(pdf, () => undefined, {times: 1});
  await Promise.all([page.waitForRequest(pdf), activate()]);
}
