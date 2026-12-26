/* A template's ticked boxes, from the form to the downloaded document. */
import {expect} from '@playwright/test';

import {download, openForm} from '../helpers/form-template';
import {test} from '../helpers/library';

test('keeps the template’s ticks, and what is changed about them', async ({
  page,
  request,
}) => {
  // Only checkboxes, so nothing can be blank and no dialog opens.
  await openForm(page, request, {
    ticked: ['Insured', 'Parking'],
    checkbox: ['Remote'],
  });
  const parking = page.getByRole('checkbox', {name: 'Parking'});
  await expect(parking).toBeChecked();

  const untouched = await download(page);
  for (const line of ['Insured: ☒', 'Parking: ☒', 'Remote: ☐']) {
    expect(untouched.text).toContain(line);
  }

  await parking.uncheck();
  await page.getByRole('checkbox', {name: 'Remote'}).check();
  const changed = await download(page);
  for (const line of ['Insured: ☒', 'Parking: ☐', 'Remote: ☒']) {
    expect(changed.text).toContain(line);
  }
});
