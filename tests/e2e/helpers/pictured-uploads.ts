/* Uploads templates that get a stored preview and thumbnail, with sign-in on. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {spawnConverter} from './converter';
import {chooseFile} from './files';
import {holdRequests} from './hold-requests';
import {test as base} from './page-errors';
import {person} from './sign-in';
import {run, wordPackage} from './word-file';

// Prepares the stored preview and thumbnail of each template that is uploaded.
export const test = base.extend<{preparesFiles: undefined}>({
  preparesFiles: [
    async ({page}, use) => {
      const converter = spawnConverter('pictures', page);
      await converter.says('connected');
      await use(undefined);
      await converter.stop();
    },
    {auto: true},
  ],
});

/** The ID of the template with this name. */
export async function templateId(page: Page, name: string): Promise<string> {
  const user = await person(page);
  const headers = {'X-Document-Account': user?.tag ?? ''};
  const list: unknown = await (
    await page.request.get('/api/templates', {headers})
  ).json();
  const entry = new RegExp(`"id":"([^"]+)","name":"${name}"`, 'u');
  return entry.exec(JSON.stringify(list))?.[1] ?? '';
}

/** The status of the stored thumbnail of the template with this name. */
async function thumbnailStatus(page: Page, name: string) {
  const id = await templateId(page, name);
  const user = await person(page);
  const headers = {'X-Document-Account': user?.tag ?? ''};
  const response = await page.request.get(`/api/templates/${id}/thumbnail`, {
    headers: {...headers, 'X-Thumbnail': '1'},
  });
  return response.status();
}

/** A Word file with a page size, without which it gets no picture. */
function sizedUpload(name: string) {
  const size = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>';
  return {
    name: `${name}.docx`,
    mimeType: '',
    buffer: wordPackage(`<w:p>${run(`${name} {{Client}}`)}</w:p>${size}`),
  };
}

/**
 * Uploads through the page, which gets the picture once it is ready. `chosen`
 * runs between the choice of the file and that wait.
 */
export async function upload(
  page: Page,
  name: string,
  chosen?: () => Promise<void>,
): Promise<void> {
  const release = await holdRequests(page, '**/api/templates/*/thumbnail');
  await chooseFile(page, sizedUpload(name));
  await chosen?.();
  await expect(page.getByRole('link', {name, exact: true})).toBeVisible();
  await expect.poll(async () => thumbnailStatus(page, name)).toBe(200);
  release();
}
