import {expect} from '@playwright/test';

import {test} from './library';

// colorNeutralBackground2 in webLightTheme and webDarkTheme.
const backgrounds = {
  light: 'rgb(250, 250, 250)',
  dark: 'rgb(31, 31, 31)',
} as const;

test('follows the system color preference without a reload', async ({page}) => {
  // The provider around the page paints the theme's background.
  async function background() {
    return page
      .locator('.fui-FluentProvider')
      .evaluate((provider) => getComputedStyle(provider).backgroundColor);
  }
  await page.emulateMedia({colorScheme: 'light'});
  await page.goto('/');
  await expect.poll(background).toBe(backgrounds.light);

  await page.emulateMedia({colorScheme: 'dark'});
  await expect.poll(background).toBe(backgrounds.dark);
  await page.emulateMedia({colorScheme: 'light'});
  await expect.poll(background).toBe(backgrounds.light);
});
