/* Checks that a signed-in file reaches only the live session that asked. */
import {Buffer} from 'node:buffer';
import {readFile} from 'node:fs/promises';

import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {holdConversions} from '../helpers/converter';
import {holdAnswer, holdRequests} from '../helpers/hold-requests';
import {errorStatus} from '../helpers/page-errors';
import {test} from '../helpers/pictured-uploads';
import {previewPdf} from '../helpers/preview-pdf';
import {signedInProfile, takeSession} from '../helpers/sign-in';
import {field, startForm} from '../helpers/signed-in-form';
import {textOf} from '../helpers/word-file';

const attachments = '**/api/downloads/*';
const requested = 'Download requested. Check your browser’s downloads.';
const unconfirmed =
  'We couldn’t confirm the download. Check your browser’s downloads before trying again.';
/** What the browser sends for the page's hidden frame. */
const frameHeaders = {
  'sec-fetch-site': 'same-origin',
  'sec-fetch-mode': 'navigate',
  'sec-fetch-dest': 'iframe',
};

const formats = [
  {
    format: 'word',
    button: 'Download Word file',
    holdsOwnFile: (bytes: Buffer) => textOf(bytes).includes('Unsent'),
  },
  {
    format: 'pdf',
    button: 'Download PDF',
    // The stand-in converter answers every request with this one PDF.
    holdsOwnFile: (bytes: Buffer) => bytes.equals(Buffer.from(previewPdf)),
  },
] as const;

/**
 * Both browsers report that they kept the refusal out of the hidden frame, as
 * the app's answers may not be framed. Chromium reports the status too.
 */
function refusedInFrame(status: number) {
  return {
    expectedErrors: async (
      {browserName}: {browserName: string},
      use: (errors: RegExp[]) => Promise<void>,
    ) => {
      const kept = /frame-ancestors 'none'/u;
      await use(
        browserName === 'chromium' ? [errorStatus(status), kept] : [kept],
      );
    },
  };
}

/** What this tab asks for and receives from now on. */
function watchDownloads(page: Page) {
  const seen = {submissions: 0, claims: [] as number[], files: 0};
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.endsWith('/documents')) {
      seen.submissions += 1;
    }
  });
  page.on('response', (response) => {
    if (new URL(response.url()).pathname.startsWith('/api/downloads/')) {
      seen.claims.push(response.status());
    }
  });
  page.on('download', () => {
    seen.files += 1;
  });
  return seen;
}

/** Gives a claim that the page would make the time to be answered. */
async function timeForAClaim(page: Page) {
  await page.evaluate(
    async () =>
      new Promise<void>((resolve) => {
        setTimeout(resolve, 1000);
      }),
  );
}

/** The page dropped the answers, and told the new account of no file. */
async function expectDiscarded(page: Page) {
  // The app gives up on a file that is not claimed after 15 seconds.
  await expect(field(page)).toHaveValue('', {timeout: 25_000});
  await expect(page.getByText(requested)).toHaveCount(0);
  await expect(page.getByText(unconfirmed)).toHaveCount(0);
  // The hidden frame is gone.
  await expect.poll(() => page.frames().length).toBe(1);
}

for (const {format, button, holdsOwnFile} of formats) {
  test.describe(`a ${format} download`, () => {
    test.describe('switched at the final session reply', () => {
      test.use(refusedInFrame(404));

      test('gives the namesake no bytes', async ({
        page,
        browser,
        baseURL,
        browserName,
      }) => {
        await startForm(page, `Reply ${format} ${browserName}`);
        const other = await signedInProfile(browser, baseURL, 'other');
        const seen = watchDownloads(page);
        const reply = await holdAnswer(page, '**/api/session');
        await page.getByRole('button', {name: button}).click();
        expect((await reply.answer).status).toBe(200);
        await takeSession(page, other);
        await reply.release();
        await expect.poll(() => seen.claims).toStrictEqual([404]);
        await expectDiscarded(page);
        expect(seen).toStrictEqual({submissions: 1, claims: [404], files: 0});
        await other.close();
      });
    });

    test('authorized before a switch delivers only its own file', async ({
      page,
      browser,
      baseURL,
      browserName,
    }) => {
      await startForm(page, `Authorized ${format} ${browserName}`);
      const other = await signedInProfile(browser, baseURL, 'other');
      const seen = watchDownloads(page);
      // The app authorizes the first profile's request, and the answer waits.
      const held = await holdAnswer(page, attachments, frameHeaders);
      const saved = page.waitForEvent('download');
      await page.getByRole('button', {name: button}).click();
      const {status, url} = await held.answer;
      expect(status).toBe(200);
      await takeSession(page, other);
      const again = await other.request.get(url, {headers: frameHeaders});
      expect(again.status()).toBe(404);
      await held.release();
      const file = await saved;
      expect(await file.failure()).toBeNull();
      expect(holdsOwnFile(await readFile(await file.path()))).toBe(true);
      expect(seen.submissions).toBe(1);
      expect(seen.files).toBe(1);
      await other.close();
    });
  });
}

test('a download switched while the tab is away claims no file', async ({
  page,
  browser,
  baseURL,
  browserName,
}) => {
  await startForm(page, `Away ${browserName}`);
  const other = await signedInProfile(browser, baseURL, 'other');
  const seen = watchDownloads(page);
  const reply = await holdAnswer(page, '**/api/session');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  expect((await reply.answer).status).toBe(200);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await takeSession(page, other);
  // The reply names the first account, and the tab has not come back yet.
  await reply.release();
  await timeForAClaim(page);
  expect(seen.claims).toStrictEqual([]);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expectDiscarded(page);
  expect(seen).toStrictEqual({submissions: 1, claims: [], files: 0});
  await other.close();
});

test.describe('a PDF download switched while the PDF is made', () => {
  test('gives the namesake no bytes', async ({
    page,
    browser,
    baseURL,
    browserName,
  }) => {
    await startForm(page, `Made ${browserName}`);
    const other = await signedInProfile(browser, baseURL, 'other');
    const seen = watchDownloads(page);
    const finish = holdConversions();
    try {
      const sent = page.waitForRequest('**/documents');
      await page.getByRole('button', {name: 'Download PDF'}).click();
      await (await sent).allHeaders();
      await takeSession(page, other);
    } finally {
      finish();
    }
    await expectDiscarded(page);
    expect(seen).toStrictEqual({submissions: 1, claims: [], files: 0});
    await other.close();
  });
});

async function expectManualRetry(page: Page, seen: {submissions: number}) {
  await expect(page.getByText(unconfirmed)).toBeVisible({timeout: 25_000});
  await expect(page.getByText(requested)).toHaveCount(0);
  await expect(field(page)).toHaveValue('Unsent');
  expect(seen.submissions).toBe(1);
  const saved = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Try again'}).press('Enter');
  expect(textOf(await readFile(await (await saved).path()))).toContain(
    'Unsent',
  );
  await expect(page.getByText(requested)).toBeVisible();
  expect(seen.submissions).toBe(2);
}

test.describe('the same account signing in again during a download', () => {
  test.use(refusedInFrame(404));

  test('keeps the answers and saves only on a manual retry', async ({
    page,
    browser,
    baseURL,
    browserName,
  }) => {
    await startForm(page, `Renewed ${browserName}`);
    const renewed = await signedInProfile(browser, baseURL, 'member');
    const seen = watchDownloads(page);
    const reply = await holdAnswer(page, '**/api/session');
    await page.getByRole('button', {name: 'Download Word file'}).click();
    expect((await reply.answer).status).toBe(200);
    await takeSession(page, renewed);
    await reply.release();
    await expect.poll(() => seen.claims).toStrictEqual([404]);
    await expectManualRetry(page, seen);
    expect(seen.files).toBe(1);
    await renewed.close();
  });
});

test('a blocked file request is not reported as requested', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Blocked ${browserName}`);
  const seen = watchDownloads(page);
  await page.route(attachments, () => undefined, {times: 1});
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await expectManualRetry(page, seen);
  expect(seen.files).toBe(1);
});

test('closing the form during the final check claims no file', async ({
  page,
  browserName,
}) => {
  await startForm(page, `Cancelled ${browserName}`);
  const seen = watchDownloads(page);
  const release = await holdRequests(page, '**/api/session');
  const checking = page.waitForRequest('**/api/session');
  await page.getByRole('button', {name: 'Download Word file'}).click();
  await checking;
  await page.keyboard.press('Escape');
  await page.getByRole('button', {name: 'Discard answers'}).click();
  await expect(field(page)).toHaveCount(0);
  release();
  await timeForAClaim(page);
  expect(seen).toStrictEqual({submissions: 1, claims: [], files: 0});
  // The hidden frame is gone.
  await expect.poll(() => page.frames().length).toBe(1);
});

test.describe('a session that ends before the file request', () => {
  test.use(refusedInFrame(401));

  test('ends the work and saves no file', async ({
    page,
    context,
    browserName,
  }) => {
    await startForm(page, `Unclaimed ${browserName}`);
    const seen = watchDownloads(page);
    // Firefox reports no response for a fulfilled request that it blocks.
    let refusal = 0;
    await page.route(
      attachments,
      async (route) => {
        await context.clearCookies();
        const headers: Record<string, string> = {
          ...(await route.request().allHeaders()),
          ...frameHeaders,
        };
        delete headers.cookie;
        const response = await route.fetch({headers});
        refusal = response.status();
        await route.fulfill({response});
      },
      {times: 1},
    );
    await page.getByRole('button', {name: 'Download Word file'}).click();
    // The app gives up on a file that is not claimed after 15 seconds.
    await expect(page.getByRole('alert')).toContainText(
      'Unsaved answers were lost',
      {timeout: 25_000},
    );
    await expect(page.getByRole('textbox')).toHaveCount(0);
    expect(refusal).toBe(401);
    expect(seen).toMatchObject({submissions: 1, files: 0});
  });
});
