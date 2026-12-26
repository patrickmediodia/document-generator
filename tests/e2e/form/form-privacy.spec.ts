/* Answers stay in the page's memory, and go only into the document request. */
import {expect} from '@playwright/test';
import type {Page} from '@playwright/test';

import {download, openForm} from '../helpers/form-template';
import {test} from '../helpers/library';

const marked = 'marked-answer-4217';

/** Everything that the browser has stored for the page. */
async function stored(page: Page) {
  const kept = await page.evaluate(async () =>
    JSON.stringify([
      Object.entries(localStorage),
      Object.entries(sessionStorage),
      document.cookie,
      await indexedDB.databases(),
      await caches.keys(),
    ]),
  );
  return kept + JSON.stringify(await page.context().cookies());
}

test('keeps an answer out of storage, addresses and other requests', async ({
  page,
  request,
}) => {
  const sent: string[] = [];
  const carried: string[] = [];
  page.on('request', (outgoing) => {
    const all = `${outgoing.url()} ${JSON.stringify(outgoing.headers())}`;
    sent.push(all);
    if (outgoing.postData()?.includes(marked) === true) {
      carried.push(new URL(outgoing.url()).pathname);
    }
  });
  await openForm(page, request, {text: ['Client']});
  await page.getByRole('textbox', {name: 'Client'}).fill(marked);

  await download(page);
  await page.getByRole('button', {name: 'Close'}).click();
  await expect(page.getByRole('link', {name: 'Offer'})).toBeFocused();

  expect(sent.join('\n')).not.toContain(marked);
  expect(carried).toHaveLength(1);
  expect(carried[0]).toMatch(/\/documents$/u);
  expect(await stored(page)).not.toContain(marked);
  expect(page.url()).not.toContain(marked);
});
