/* Lets time pass in the page, for what must not happen. */
import type {Page} from '@playwright/test';

export async function passTime(
  page: Page,
  milliseconds: number,
): Promise<void> {
  await page.evaluate(
    async (wait) =>
      new Promise<void>((resolve) => {
        setTimeout(resolve, wait);
      }),
    milliseconds,
  );
}
