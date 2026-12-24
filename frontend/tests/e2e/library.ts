/* The test function for the gallery, and ways to fill its library. */
import type {Buffer} from 'node:buffer';

import {test as base, expect} from '@playwright/test';
import type {APIRequestContext, JSHandle, Page} from '@playwright/test';

import {wordDocument} from './word-file';

const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

async function emptyLibrary(request: APIRequestContext) {
  const response = await request.get('/api/templates');
  const body: unknown = await response.json();
  const ids = JSON.stringify(body).matchAll(/"id":"(?<id>[^"]+)"/gu);
  for (const match of ids) {
    await request.delete(`/api/templates/${match.groups?.id ?? ''}`);
  }
}

/** Every test that uses this starts from an empty library. */
export const test = base.extend<{startsEmpty: undefined}>({
  startsEmpty: [
    async ({request}, use) => {
      await emptyLibrary(request);
      await use(undefined);
    },
    {auto: true},
  ],
});

/** Adds templates through the API. The last one is shown first. */
export async function addTemplates(
  request: APIRequestContext,
  ...names: string[]
): Promise<void> {
  for (const name of names) {
    const response = await request.post('/api/templates', {
      params: {filename: `${name}.docx`},
      headers: {'content-type': wordType},
      data: wordDocument('For {{client}} on {{date}}.'),
    });
    expect(response.status()).toBe(201);
  }
}

/** A file to hand to the file picker. */
export function wordUpload(
  name: string,
  ...lines: string[]
): {name: string; mimeType: string; buffer: Buffer} {
  return {
    name,
    mimeType: '',
    buffer: wordDocument(...(lines.length > 0 ? lines : ['{{client}}'])),
  };
}

export async function chooseFile(
  page: Page,
  file: ReturnType<typeof wordUpload>,
): Promise<void> {
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('button', {name: 'Upload'}).click();
  await (await chooser).setFiles(file);
}

/** A drag that carries one Word file, as a browser would. */
export async function draggedFile(
  page: Page,
  name: string,
): Promise<JSHandle<DataTransfer>> {
  const bytes = [...wordDocument('{{client}}')];
  return page.evaluateHandle(
    ([fileName, content]) => {
      const transfer = new DataTransfer();
      transfer.items.add(new File([new Uint8Array(content)], fileName));
      return transfer;
    },
    [name, bytes] as const,
  );
}
