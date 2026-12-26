/* Hands Word files to the page as a person would. */
import type {Buffer} from 'node:buffer';

import type {JSHandle, Page} from '@playwright/test';

import {wordDocument} from './word-file';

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
