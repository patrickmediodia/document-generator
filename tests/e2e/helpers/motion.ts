/* Waiting for what moves on the page. */
import type {Page} from '@playwright/test';

/** A dialog or message that still fades in has less contrast than it will. */
export async function waitForMotion(page: Page): Promise<void> {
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

export async function holdStill(page: Page): Promise<void> {
  const devtools = await page.context().newCDPSession(page);
  await devtools.send('Animation.enable');
  await devtools.send('Animation.setPlaybackRate', {playbackRate: 0});
}
