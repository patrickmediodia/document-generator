/* The template library behind the browser tests. */
import type {Buffer} from 'node:buffer';

import {expect} from '@playwright/test';
import type {APIRequestContext} from '@playwright/test';

import {test as base} from './page-errors';
import {wordDocument} from './word-file';

export const thumbnailPath = /^\/api\/templates\/[^/]+\/thumbnail$/u;
const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

async function listedIds(request: APIRequestContext, path: string) {
  const response = await request.get(path);
  const body: unknown = await response.json();
  const ids = JSON.stringify(body).matchAll(/"id":"(?<id>[^"]+)"/gu);
  return Array.from(ids, (match) => match.groups?.id ?? '');
}

/** Moves a template to the recycle bin and deletes it for good. */
export async function deleteForGood(
  request: APIRequestContext,
  id: string,
): Promise<void> {
  await request.delete(`/api/templates/${id}`);
  await request.delete(`/api/recycle-bin/${id}`);
}

async function emptyLibrary(request: APIRequestContext) {
  for (const id of await listedIds(request, '/api/templates')) {
    await request.delete(`/api/templates/${id}`);
  }
  for (const id of await listedIds(request, '/api/recycle-bin')) {
    await request.delete(`/api/recycle-bin/${id}`);
  }
}

/**
 * Every test that uses this starts from an empty library, and fails on a page
 * error that it does not expect.
 */
export const test = base.extend<{startsEmpty: undefined}>({
  startsEmpty: [
    async ({request, context}, use) => {
      await emptyLibrary(request);
      // These tests have no picture converter. Use the icon unless a page
      // supplies its own thumbnail route.
      await context.route('/api/templates/*/thumbnail', async (route) => {
        const sent = route.request();
        expect(sent.method()).toBe('GET');
        expect(sent.headers()['x-thumbnail']).toBe('1');
        expect(sent.headers()['x-preview-check']).toBeUndefined();
        expect(sent.postData()).toBeNull();
        await route.fulfill({contentType: 'text/plain', body: 'No picture'});
      });
      await use(undefined);
    },
    {auto: true},
  ],
});

/** The content of the file that the template of this name is added from. */
function templateFile(name: string) {
  return wordDocument(`${name}: for {{client}} on {{date}}.`);
}

/** The file of a template that is in the library, under another file name. */
export function storedUpload(
  name: string,
  fileName: string,
): {name: string; mimeType: string; buffer: Buffer} {
  return {name: fileName, mimeType: '', buffer: templateFile(name)};
}

/** Adds templates through the API. The last one is shown first. */
export async function addTemplates(
  request: APIRequestContext,
  ...names: string[]
): Promise<void> {
  for (const name of names) {
    const response = await request.post('/api/templates', {
      params: {filename: `${name}.docx`},
      headers: {'content-type': wordType},
      // The name is in the file, because one file is stored once.
      data: templateFile(name),
    });
    expect(response.status()).toBe(201);
  }
}

/** Adds one template from the given file, and gives its ID. */
export async function addDocument(
  request: APIRequestContext,
  name: string,
  data: Buffer,
): Promise<string> {
  const response = await request.post('/api/templates', {
    params: {filename: `${name}.docx`},
    headers: {'content-type': wordType},
    data,
  });
  expect(response.status()).toBe(201);
  const body: unknown = await response.json();
  return /"id":"(?<id>[^"]+)"/u.exec(JSON.stringify(body))?.groups?.id ?? '';
}
