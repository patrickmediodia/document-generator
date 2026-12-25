/* The drawer in a computer window, whose scroll bar takes some of the width. */
import {expect} from '@playwright/test';

import {openForm} from './form-template';
import {addTemplates, test} from './library';

// Headless Chromium hides scroll bars, as a phone does.
test.use({launchOptions: {ignoreDefaultArgs: ['--hide-scrollbars']}});

test('stays inside a narrow window with a scroll bar', async ({
  page,
  request,
}) => {
  await page.setViewportSize({width: 600, height: 500});
  // Enough cards to make the gallery behind the drawer scroll.
  await addTemplates(request, 'Invoice', 'Receipt', 'Letter', 'Contract');
  await openForm(page, request, {text: ['Client']});

  const found = await page.getByRole('dialog').boundingBox();

  expect(found?.x).toBe(0);
});
