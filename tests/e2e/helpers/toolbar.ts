/* Operates the menus above the active templates. */
import type {Page} from '@playwright/test';

export async function chooseView(page: Page, name: string): Promise<void> {
  await page.getByRole('button', {name: /^View, /u}).click();
  await page.getByRole('menuitemradio', {name}).click();
}

export async function openRecycleBin(page: Page): Promise<void> {
  await page.getByRole('button', {name: 'More', exact: true}).click();
  await page.getByRole('menuitem', {name: 'Recycle bin'}).click();
}
