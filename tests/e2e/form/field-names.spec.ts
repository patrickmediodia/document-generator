/* Checks that Word fields with punctuation get the right answers. */
import {expect} from '@playwright/test';

import {download, openForm} from '../helpers/form-template';
import {test} from '../helpers/library';

test('keeps each unusual name separate in the Word file', async ({
  page,
  request,
}) => {
  const labels = new Map([
    ['a', 'A'],
    ['a[0]', 'A[0]'],
    ['a.b', 'A.b'],
    ['Mr. Smith', 'Mr. Smith'],
    ["it's", "It's"],
    ['__proto__', 'Proto'],
  ]);
  const names = [...labels.keys()];
  await openForm(page, request, {text: names});
  for (const [key, name] of labels) {
    await page.getByRole('textbox', {name, exact: true}).fill(`For ${key}`);
  }

  const file = await download(page);

  expect(file.text).toBe(
    names.map((name) => `${name}: For ${name}`).join('\n'),
  );
});
