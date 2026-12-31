/* Checks blank preview requests and supplies browser test responses. */
import {Buffer} from 'node:buffer';
import {expect} from '@playwright/test';
import type {Page, Route} from '@playwright/test';

import {previewPdf} from './preview-pdf';

const tag = '"current"';

export function pdfResponse(
  body: Buffer | string = previewPdf,
): Parameters<Route['fulfill']>[0] {
  return {
    body,
    contentType: 'application/pdf',
    headers: {etag: tag, 'content-length': String(Buffer.byteLength(body))},
  };
}

export async function servePreview(
  page: Page,
  send: (route: Route) => Promise<void> = async (route) =>
    route.fulfill(pdfResponse()),
  check: (route: Route) => Promise<void> = async (route) =>
    route.fulfill({status: 204}),
): Promise<void> {
  await page.route('/api/templates/*/preview', async (route) => {
    const sent = route.request();
    expect(sent.method()).toBe('GET');
    expect(sent.postData()).toBeNull();
    const headers = sent.headers();
    expect(headers['x-preview']).toBe('1');
    expect(headers.range).toBeUndefined();
    expect(headers['if-range']).toBeUndefined();
    if (headers['x-preview-check'] === undefined) {
      await send(route);
    } else {
      expect(headers['x-preview-check']).toBe(tag);
      await check(route);
    }
  });
}
