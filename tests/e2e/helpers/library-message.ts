/* Locates the dismissible library message in browser tests. */
import type {Locator, Page} from '@playwright/test';

export function libraryMessage(page: Page): Locator {
  return page
    .getByRole('group')
    .filter({has: page.getByRole('button', {name: 'Dismiss', exact: true})});
}
