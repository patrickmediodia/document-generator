import {expect} from '@playwright/test';

import {test} from '../helpers/library';

// colorNeutralBackground2 in webLightTheme and webDarkTheme.
const backgrounds = {
  light: 'rgb(250, 250, 250)',
  dark: 'rgb(31, 31, 31)',
} as const;

test('follows the system color preference without a reload', async ({page}) => {
  // What holds the app bar and the page paints the theme's background.
  async function background() {
    return page.getByRole('banner').evaluate((appBar) => {
      const painted = appBar.parentElement ?? appBar;
      return getComputedStyle(painted).backgroundColor;
    });
  }
  await page.emulateMedia({colorScheme: 'light'});
  await page.goto('/');
  await expect.poll(background).toBe(backgrounds.light);

  await page.emulateMedia({colorScheme: 'dark'});
  await expect.poll(background).toBe(backgrounds.dark);
  await page.emulateMedia({colorScheme: 'light'});
  await expect.poll(background).toBe(backgrounds.light);
});
