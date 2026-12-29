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
