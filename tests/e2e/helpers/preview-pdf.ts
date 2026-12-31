/* Supplies a two-page PDF for the stand-in converter and preview responses. */
import {Buffer} from 'node:buffer';
import {expect} from '@playwright/test';
import type {Page, Route} from '@playwright/test';

function pageObject(contents: number) {
  return `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 360 540] /Resources << /Font << /F 3 0 R >> >> /Contents ${contents} 0 R >>`;
}

function stream(text: string, y: number) {
  const body = `BT /F 20 Tf 32 ${y} Td (${text}) Tj ET`;
  return `<< /Length ${body.length} >>\nstream\n${body}\nendstream`;
}

function makePdf() {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Count 2 /Kids [4 0 R 6 0 R] >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    pageObject(5),
    stream('First page', 480),
    pageObject(7),
    stream('Final page', 40),
  ];
  let file = '%PDF-1.4\n';
  const entries = objects.map((body, index) => {
    const offset = String(file.length).padStart(10, '0');
    file += `${index + 1} 0 obj\n${body}\nendobj\n`;
    return `${offset} 00000 n \n`;
  });
  const size = objects.length + 1;
  const xref = `xref\n0 ${size}\n0000000000 65535 f \n${entries.join('')}`;
  const trailer = `trailer\n<< /Root 1 0 R /Size ${size} >>\nstartxref\n${file.length}\n%%EOF\n`;
  return Buffer.from(file + xref + trailer);
}

export const previewPdf = makePdf();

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
  status = 204,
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
      await route.fulfill({status});
    }
  });
}
