/* The template that the form's browser tests fill in. */
import {readFile} from 'node:fs/promises';

import {expect} from '@playwright/test';
import type {APIRequestContext, Page} from '@playwright/test';

import {addDocument} from './library';
import {formDocument, textOf} from './word-file';
import type {FormFields} from './word-file';

export const cities = ['Leeds', 'London', 'Paris'];

export const everyKind: FormFields = {
  text: ['Client', 'Address'],
  date: ['Start date'],
  dropdown: {Office: ['Manila', 'Taguig']},
  combobox: {City: cities},
  checkbox: ['Remote'],
};

export async function expectForm(page: Page, name: string): Promise<void> {
  await expect(page.getByRole('heading', {level: 1, name})).toBeFocused();
}

/** Adds a template and opens its form by its address. Gives the address. */
export async function openForm(
  page: Page,
  request: APIRequestContext,
  fields: FormFields = everyKind,
): Promise<string> {
  const id = await addDocument(request, 'Offer', formDocument(fields));
  const address = `/#/templates/${id}`;
  await page.goto(address);
  await expectForm(page, 'Offer');
  return address;
}

/** Presses Download, and gives the saved file's name and text. */
export async function download(
  page: Page,
  press: () => Promise<void> = async () => {
    await page.getByRole('button', {name: 'Download Word file'}).click();
  },
): Promise<{name: string; text: string}> {
  const saving = page.waitForEvent('download');
  await press();
  const saved = await saving;
  const file = await readFile(await saved.path());
  return {name: saved.suggestedFilename(), text: textOf(file)};
}
