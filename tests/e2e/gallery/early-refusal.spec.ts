/* Checks that the page shows a refusal that comes before its file is sent. */
import {Buffer} from 'node:buffer';
import {request as openRequest} from 'node:http';
import type {ClientRequest} from 'node:http';

import {expect} from '@playwright/test';
import type {APIRequestContext} from '@playwright/test';

import {chooseFile, wordUpload} from '../helpers/files';
import {test} from '../helpers/library';
import {errorStatus} from '../helpers/page-errors';

/** The uploads that the app holds at once. */
const places = 16;

/** Starts an upload that sends one byte and then stays silent. */
async function holdPlace(address: string): Promise<ClientRequest> {
  const upload = openRequest(new URL('/api/templates?filename=a', address), {
    method: 'POST',
    headers: {
      'content-type':
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      'content-length': '1000',
    },
  });
  // Dropping it at the end of the test is not a fault.
  upload.on('error', () => undefined);
  return new Promise((resolve) => {
    upload.write('x', () => {
      resolve(upload);
    });
  });
}

/** The status of an upload that is refused whether or not there is a place. */
async function probe(request: APIRequestContext) {
  const response = await request.post('/api/templates?filename=a', {data: 'x'});
  return response.status();
}

test.use({
  // Only Chromium logs an answer with an error status.
  expectedErrors: async ({browserName}, use) => {
    await use(browserName === 'chromium' ? [errorStatus(503)] : []);
  },
});

test('shows why an upload was refused before it had arrived', async ({
  page,
  request,
  baseURL,
}, testInfo) => {
  const address = baseURL ?? '';
  const held = await Promise.all(
    Array.from({length: places}, () => holdPlace(address)),
  );
  try {
    await expect.poll(() => probe(request)).toBe(503);
    await page.goto('/');
    const refusal = page.waitForResponse(
      (response) => response.request().method() === 'POST',
    );

    // Large enough to be still on its way when the app answers.
    await chooseFile(page, {
      ...wordUpload('Notes.docx'),
      buffer: Buffer.alloc(9 * 1024 * 1024),
    });

    // The app closes a connection whose answer came before its body. The
    // development server keeps the browser's open, and takes the rest itself.
    expect((await refusal).headers().connection).toBe(
      testInfo.project.name.startsWith('development') ? 'keep-alive' : 'close',
    );
    await expect(
      page.getByRole('group', {name: "Couldn't upload Notes.docx."}),
    ).toContainText(
      'Many files are being checked just now. Try again in a minute.',
    );
  } finally {
    for (const upload of held) {
      upload.destroy();
    }
  }
});
