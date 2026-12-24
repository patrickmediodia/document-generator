import {expect, test} from '@playwright/test';
import type {Page} from '@playwright/test';

// colorNeutralBackground2 in webLightTheme and webDarkTheme.
const backgrounds = {
  light: 'rgb(250, 250, 250)',
  dark: 'rgb(31, 31, 31)',
} as const;

const schemes = ['light', 'dark'] as const;

async function expectBackground(page: Page, color: string) {
  await expect(page.getByRole('main')).toHaveCSS('background-color', color);
}

test('follows the system color preference without a reload', async ({page}) => {
  await page.emulateMedia({colorScheme: 'light'});
  await page.goto('/');
  await expectBackground(page, backgrounds.light);
  await page.evaluate(() => {
    document.body.dataset.loadedOnce = 'true';
  });

  await page.emulateMedia({colorScheme: 'dark'});
  await expectBackground(page, backgrounds.dark);
  await page.emulateMedia({colorScheme: 'light'});
  await expectBackground(page, backgrounds.light);
  await expect(page.locator('body')).toHaveAttribute(
    'data-loaded-once',
    'true',
  );
});

async function expectLaidOut(page: Page) {
  const status = page.getByRole('status');
  await expect(status).toBeInViewport({ratio: 1});
  const layout = await page.evaluate(() => {
    const root = document.documentElement;
    const main = document.querySelector('main')?.getBoundingClientRect();
    const text = document.querySelector('[role="status"]');
    return {
      overflow: root.scrollWidth - root.clientWidth,
      main: main && [main.x, main.y, main.width, main.height],
      window: [0, 0, root.clientWidth, root.clientHeight],
      clipped: text ? text.scrollWidth - text.clientWidth : undefined,
    };
  });
  expect(layout.overflow).toBe(0);
  expect(layout.main).toStrictEqual(layout.window);
  expect(layout.clipped).toBe(0);
}

for (const colorScheme of schemes) {
  for (const width of [320, 390, 1280]) {
    test(`fills a ${width}px wide window in ${colorScheme}`, async ({page}) => {
      await page.setViewportSize({width, height: 640});
      await page.emulateMedia({colorScheme});

      await page.goto('/');
      await expect(page.getByRole('status')).toHaveText('API connected.');
      await expectBackground(page, backgrounds[colorScheme]);
      await expectLaidOut(page);

      // The unavailable message is the longest one.
      await page.route('/api/health', (route) => route.abort());
      await page.reload();
      await expect(page.getByRole('status')).toHaveText(
        'API unavailable. Start the backend and reload this page.',
      );
      await expectLaidOut(page);
    });
  }

  test(`loads cleanly and only from its own host in ${colorScheme}`, async ({
    page,
    baseURL,
  }) => {
    const errors: string[] = [];
    const hosts = new Set<string>();
    page.on('console', (message) => {
      if (message.type() === 'error') {
        errors.push(message.text());
      }
    });
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('request', (request) => hosts.add(new URL(request.url()).host));
    await page.emulateMedia({colorScheme});

    await page.goto('/');
    await expect(page.getByRole('status')).toHaveText('API connected.');
    // eslint-disable-next-line playwright/no-networkidle -- Only a quiet network shows that no late request leaves the host.
    await page.waitForLoadState('networkidle');

    expect(errors).toStrictEqual([]);
    expect([...hosts]).toStrictEqual([new URL(baseURL ?? '').host]);
  });
}
