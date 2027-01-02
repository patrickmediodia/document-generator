/* Uploads templates that get a stored preview and thumbnail, with sign-in on. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {spawnConverter} from './converter';
import {chooseFile} from './files';
import {holdRequests} from './hold-requests';
import {test as base} from './page-errors';
import {person} from './sign-in';
import {run, wordPackage} from './word-file';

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

export async function templateId(page: Page, name: string): Promise<string> {
  const user = await person(page);
  const headers = {'X-Document-Account': user?.tag ?? ''};
  const list: unknown = await (
    await page.request.get('/api/templates', {headers})
  ).json();
  const entry = new RegExp(`"id":"([^"]+)","name":"${name}"`, 'u');
  return entry.exec(JSON.stringify(list))?.[1] ?? '';
}

async function thumbnailStatus(page: Page, name: string) {
  const id = await templateId(page, name);
  const user = await person(page);
  const headers = {'X-Document-Account': user?.tag ?? ''};
  const response = await page.request.get(`/api/templates/${id}/thumbnail`, {
    headers: {...headers, 'X-Thumbnail': '1'},
  });
  return response.status();
}

function uploadWithPageSize(name: string) {
  const size = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>';
  return {
    name: `${name}.docx`,
    mimeType: '',
    buffer: wordPackage(`<w:p>${run(`${name} {{Client}}`)}</w:p>${size}`),
  };
}

async function expectPrepared(page: Page, name: string): Promise<void> {
  await expect(page.getByRole('link', {name, exact: true})).toBeVisible();
  await expect
    .poll(async () => thumbnailStatus(page, name), {timeout: 30_000})
    .toBe(200);
}

export async function uploadPrepared(page: Page, name: string): Promise<void> {
  await chooseFile(page, uploadWithPageSize(name));
  await expectPrepared(page, name);
}

export async function upload(
  page: Page,
  name: string,
  afterChoosing?: () => Promise<void>,
): Promise<void> {
  const release = await holdRequests(page, '**/api/templates/*/thumbnail');
  await chooseFile(page, uploadWithPageSize(name));
  await afterChoosing?.();
  await expectPrepared(page, name);
  release();
}

export async function leaveStoredFilesUnanswered(page: Page): Promise<void> {
  await page.route(
    /\/api\/templates\/[^/]+\/(?:preview|thumbnail)$/u,
    () => undefined,
  );
}

// Chromium would report a thumbnail that the end of a session cuts off.
export async function leaveThumbnailsUnanswered(page: Page): Promise<void> {
  await page.route('**/api/templates/*/thumbnail', () => undefined);
}
