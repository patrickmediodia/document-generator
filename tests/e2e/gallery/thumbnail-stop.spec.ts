/* Checks that leaving a half-read thumbnail causes no browser error. */
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {createServer} from 'node:http';
import {expect} from '@playwright/test';

import {addTemplates, test} from '../helpers/library';

test('logs nothing when it stops reading a thumbnail', async ({
  page,
  request,
}) => {
  // A fulfilled route arrives whole, so a server sends the start and waits.
  const stalled = createServer((_, response) => {
    response.writeHead(200, {
      'content-type': 'image/png',
      'content-length': '1000',
    });
    response.write('x');
  }).listen(0, '127.0.0.1');
  await once(stalled, 'listening');
  try {
    const address = stalled.address();
    assert(typeof address === 'object' && address !== null);
    await addTemplates(request, 'Offer');
    const elsewhere = `http://127.0.0.1:${address.port}/`;
    await page.route('/api/templates/*/thumbnail', async (route) =>
      route.continue({url: elsewhere}),
    );
    // The browser reports the answer under the address that sent it.
    const started = page.waitForResponse(
      (response) =>
        response.url() === elsewhere || response.url().endsWith('/thumbnail'),
    );
    await page.goto('/');
    await started;

    await page.getByRole('button', {name: 'More'}).click();
    await page.getByRole('menuitem', {name: 'Recycle bin'}).click();

    await expect(
      page.getByRole('heading', {name: 'Recycle bin', exact: true}),
    ).toBeVisible();
  } finally {
    stalled.closeAllConnections();
    stalled.close();
  }
});
