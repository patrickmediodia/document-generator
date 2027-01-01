/* Opens a template's form with sign-in on. */
import type {Locator, Page} from '@playwright/test';

import {leaveStoredFilesUnanswered, uploadPrepared} from './pictured-uploads';
import {login} from './sign-in';

export async function openForm(page: Page, name: string): Promise<void> {
  await page.getByRole('link', {name, exact: true}).click();
  await page.getByRole('button', {name: 'Use this template'}).click();
}

export function field(page: Page): Locator {
  return page.getByRole('textbox', {name: 'Client'});
}

/** Signs in as a member, uploads a template and types an answer in its form. */
export async function startForm(page: Page, name: string): Promise<void> {
  await leaveStoredFilesUnanswered(page);
  await page.goto('/');
  await login(page, 'member');
  await uploadPrepared(page, name);
  await openForm(page, name);
  await field(page).fill('Unsent');
}
