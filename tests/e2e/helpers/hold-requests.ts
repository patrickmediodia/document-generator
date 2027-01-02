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

interface HeldAnswer {
  answer: Promise<{status: number; url: string}>;
  release: () => Promise<void>;
}

export async function holdAnswer(
  page: Page,
  path: string | RegExp,
  browserOnlyHeaders: Record<string, string> = {},
): Promise<HeldAnswer> {
  let release!: () => void;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let arrived!: (answer: {status: number; url: string}) => void;
  const answer = new Promise<{status: number; url: string}>((resolve) => {
    arrived = resolve;
  });
  let delivered!: () => void;
  const done = new Promise<void>((resolve) => {
    delivered = resolve;
  });
  await page.route(
    path,
    async (route) => {
      const request = route.request();
      const response = await route.fetch({
        headers: {...(await request.allHeaders()), ...browserOnlyHeaders},
      });
      arrived({status: response.status(), url: request.url()});
      await released;
      await route.fulfill({response});
      delivered();
    },
    {times: 1},
  );
  return {
    answer,
    async release() {
      release();
      await done;
    },
  };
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
