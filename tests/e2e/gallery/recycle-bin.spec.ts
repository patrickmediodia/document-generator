/* Deleting, restoring and deleting for good, in the running app. */
import {expect} from '@playwright/test';
import type {APIRequestContext, Page} from '@playwright/test';

import {openRecycleBin} from '../helpers/toolbar';
import {recordAnnouncements} from '../helpers/announced';
import {expectNoViolations} from '../helpers/axe';
import {storedUpload, addDocument, test} from '../helpers/library';
import {libraryMessage as message} from '../helpers/library-message';
import {causesErrors, errorStatus} from '../helpers/page-errors';
import {chooseFile} from '../helpers/files';
import {wordDocument} from '../helpers/word-file';
import {openPendingPreview} from '../helpers/hold-requests';

function button(page: Page, name: string) {
  return page.getByRole('button', {name, exact: true});
}

function heading(page: Page, name: string) {
  return page.getByRole('heading', {name, exact: true});
}

async function add(request: APIRequestContext, name: string, text = name) {
  return addDocument(request, name, wordDocument(`${text}: {{client}}.`));
}

async function bin(request: APIRequestContext, id: string) {
  await request.delete(`/api/templates/${id}`);
}

test('deletes and undoes with the keyboard', async ({page, request}) => {
  await add(request, 'Offer');
  await add(request, 'Invoice');
  await page.goto('/');

  await button(page, 'Delete Invoice').press('Enter');
  await expect(message(page)).toContainText(
    '"Invoice" is in the recycle bin. You can restore it for 30 days.',
  );
  await expect(message(page)).toBeFocused();
  await expectNoViolations(page);
  await page.keyboard.press('Tab');
  await expect(button(page, 'Undo')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(message(page)).toContainText('"Invoice" is back.');
  await expect(
    page.getByRole('link', {name: 'Invoice', exact: true}),
  ).toBeFocused();
});

test('restores from the bin and returns, with the keyboard', async ({
  page,
  request,
}) => {
  await add(request, 'Offer');
  await add(request, 'Invoice');
  await page.goto('/');
  await button(page, 'Delete Invoice').press('Enter');
  await expect(message(page)).toContainText('is in the recycle bin.');
  await button(page, 'More').press('Enter');
  await expect(page.getByRole('menuitem', {name: 'Recycle bin'})).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(heading(page, 'Recycle bin')).toBeFocused();
  await expect(page.getByRole('listitem')).toContainText([
    'Removed for good in 30 days',
  ]);
  await expectNoViolations(page);

  await button(page, 'Restore Invoice').press('Enter');
  await expect(message(page)).toContainText('"Invoice" is back.');
  await expect(heading(page, 'The recycle bin is empty.')).toBeVisible();
  await expect(heading(page, 'Recycle bin')).toBeFocused();
  await expectNoViolations(page);

  await page.getByRole('link', {name: 'Templates'}).press('Enter');
  await expect(
    page.getByRole('button', {name: 'More', exact: true}),
  ).toBeFocused();
  await expect(heading(page, 'Invoice')).toBeVisible();
});

test('presses nothing twice while Enter is held', async ({page, request}) => {
  await add(request, 'Offer');
  await add(request, 'Invoice');
  await page.goto('/');

  await button(page, 'Delete Invoice').focus();
  await page.keyboard.down('Enter');
  await expect(message(page)).toBeFocused();
  await page.keyboard.down('Enter');
  await page.keyboard.up('Enter');

  await expect(heading(page, 'Offer')).toBeVisible();
  await expect(message(page)).toContainText('is in the recycle bin.');
});

for (const width of [1280, 390]) {
  test(`keeps focus on the message after a slow double click at ${width} px`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({width, height: 800});
    for (const name of ['Offer', 'Contract', 'Report', 'Invoice']) {
      await add(request, name);
    }
    await page.goto('/');
    await button(page, 'Delete Invoice').hover();
    await page.mouse.down();
    await page.mouse.up();
    await expect(message(page)).toBeFocused();

    // The mouse has not moved, and another card has come up under it.
    await page.mouse.down({clickCount: 2});
    await page.mouse.up({clickCount: 2});

    await expect(message(page)).toBeFocused();
    await expect(page.getByRole('button', {name: /^Delete /u})).toHaveCount(3);
  });
}

test('asks before deleting for good, and keeps focus', async ({
  page,
  request,
}) => {
  await bin(request, await add(request, 'Offer'));
  await bin(request, await add(request, 'Invoice'));
  await page.goto('/recycle-bin');
  const opener = button(page, 'Delete for good: Invoice');

  await opener.focus();
  await page.keyboard.down('Enter');
  await expect(button(page, 'Cancel')).toBeFocused();
  await page.keyboard.down('Enter');
  await page.keyboard.up('Enter');
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await expectNoViolations(page);
  await page.keyboard.press('Escape');
  await expect(opener).toBeFocused();

  await opener.press('Enter');
  await button(page, 'Delete for good').press('Enter');
  await expect(message(page)).toContainText('"Invoice" was deleted for good.');
  await expect(heading(page, 'Offer')).toBeFocused();
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('says so when someone else has restored it meanwhile', async ({
    page,
    request,
  }) => {
    const id = await add(request, 'Offer');
    await bin(request, id);
    await page.goto('/recycle-bin');
    await expect(heading(page, 'Offer')).toBeVisible();
    await request.post(`/api/recycle-bin/${id}/restore`);

    await button(page, 'Delete for good: Offer').press('Enter');
    await button(page, 'Delete for good').press('Enter');

    await expect(message(page)).toContainText(
      '"Offer" is no longer in the recycle bin. The list is up to date now.',
    );
    await expect(heading(page, 'The recycle bin is empty.')).toBeVisible();
    await expect(heading(page, 'Recycle bin')).toBeFocused();
  });
});

async function recordUrgent(page: Page) {
  const urgent: string[] = [];
  await recordAnnouncements(page, (text, priority) => {
    if (priority === 'high') {
      urgent.push(text);
    }
  });
  return urgent;
}

test('offers to restore an uploaded file, the current one first', async ({
  page,
  request,
}) => {
  const urgent = await recordUrgent(page);
  const old = await addDocument(
    request,
    'Invoice',
    storedUpload('Invoice', 'Invoice.docx').buffer,
  );
  await bin(request, old);
  await add(request, 'Invoice', 'Newer');
  await page.goto('/');

  await chooseFile(page, storedUpload('Invoice', 'Invoice copy.docx'));

  await expect(message(page)).toContainText(
    'Another template is called "Invoice" now, and may have replaced it.',
  );
  await expectNoViolations(page);
  await expect
    .poll(() => urgent.join(' '))
    .toContain('Show current Restore old');
  await button(page, 'Show current').press('Enter');
  await expect(heading(page, 'Invoice')).toBeFocused();
  await button(page, 'Restore old').press('Enter');
  await expect(message(page)).toContainText(
    'Your template is back as "Invoice (2)".',
  );
  await expect(message(page)).toBeFocused();
  await expect(heading(page, 'Invoice (2)')).toBeVisible();
});

async function holdAnswer(page: Page, path: string) {
  let notify: () => void;
  let release: () => void;
  const sent = new Promise<void>((resolve) => {
    notify = resolve;
  });
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    path,
    async (route) => {
      const response = await route.fetch();
      notify();
      await held;
      await route.fulfill({response});
    },
    {times: 1},
  );
  return {sent, release: () => release()};
}

const copy = storedUpload('Offer', 'Copy.docx');
const inBin = 'This template is in the recycle bin.';

async function visitGallery(page: Page) {
  const said = await recordAnnouncements(page);
  await bin(
    page.request,
    await addDocument(page.request, 'Offer', copy.buffer),
  );
  await page.goto('/');
  await expect(button(page, 'Upload')).toBeEnabled();
  return said;
}

async function expectNoBinMessageOnReturn(page: Page, said: string[]) {
  said.length = 0;
  await page.goBack();
  await expect(
    page.getByRole('button', {name: 'More', exact: true}),
  ).toBeFocused();
  await expect(message(page)).toHaveCount(0);
  expect(said.join(' ')).not.toContain(inBin);
}

async function openBinDuringUpload(page: Page) {
  const said = await visitGallery(page);
  const upload = await holdAnswer(page, '/api/templates?*');
  await chooseFile(page, copy);
  await upload.sent;
  await openRecycleBin(page);
  return async () => {
    const finished = page.waitForResponse('/api/templates?*');
    upload.release();
    await finished;
    return said;
  };
}

async function restoreInBin(page: Page, name: string) {
  await button(page, `Restore ${name}`).click();
  await expect(message(page)).toContainText(`"${name}" is back.`);
}

test('ignores a late upload about a restored template', async ({page}) => {
  const finish = await openBinDuringUpload(page);
  await restoreInBin(page, 'Offer');
  await expectNoBinMessageOnReturn(page, await finish());
});

test('ignores a late upload about a template deleted for good', async ({
  page,
}) => {
  const finish = await openBinDuringUpload(page);
  await button(page, 'Delete for good: Offer').click();
  await button(page, 'Delete for good').click();
  await expect(message(page)).toContainText('"Offer" was deleted for good.');
  await expectNoBinMessageOnReturn(page, await finish());
});

test('keeps a late upload after a different template leaves the bin', async ({
  page,
  request,
}) => {
  await bin(request, await add(request, 'Invoice'));
  const finish = await openBinDuringUpload(page);
  await restoreInBin(page, 'Invoice');
  const said = await finish();
  await page.goBack();
  await expect(button(page, 'Restore')).toBeVisible();
  await expect.poll(() => said.join(' ')).toContain(inBin);
});

test('forgets an upload after a gallery restore finishes in the bin', async ({
  page,
}) => {
  const said = await visitGallery(page);
  const restore = await holdAnswer(page, '/api/recycle-bin/*/restore');
  await chooseFile(page, copy);
  await button(page, 'Restore').click();
  await restore.sent;
  await openRecycleBin(page);
  await expect(heading(page, 'The recycle bin is empty.')).toBeVisible();
  const refreshed = page.waitForResponse('/api/recycle-bin');
  restore.release();
  await refreshed;
  await expectNoBinMessageOnReturn(page, said);
  await expect(heading(page, 'Offer')).toBeVisible();
});

async function returnDuringRestore(page: Page) {
  await add(page.request, 'Agreement');
  await visitGallery(page);
  await chooseFile(page, copy);
  await expect(button(page, 'Restore')).toBeVisible();
  const restore = await holdAnswer(page, '/api/recycle-bin/*/restore');
  await openRecycleBin(page);
  await button(page, 'Restore Offer').click();
  await restore.sent;
  await page.goBack();
  await expect(button(page, 'Dismiss')).toBeVisible();
  return async () => {
    restore.release();
    await expect(heading(page, 'Offer')).toBeVisible();
    await expect(message(page)).toHaveCount(0);
  };
}

test('focuses Upload when a late restore clears a focused message', async ({
  page,
}) => {
  const finish = await returnDuringRestore(page);
  await button(page, 'Dismiss').focus();
  await finish();
  await expect(button(page, 'Upload')).toBeFocused();
});

test('keeps search focus when a late restore clears a message', async ({
  page,
}) => {
  const finish = await returnDuringRestore(page);
  const search = page.getByRole('searchbox');
  await search.fill('Off');
  await finish();
  await expect(search).toBeFocused();
});

test.describe(() => {
  test.use(causesErrors(errorStatus(404)));

  test('ignores a late Show answer about a restored template', async ({
    page,
    request,
  }) => {
    const said = await recordAnnouncements(page);
    const id = await addDocument(request, 'Offer', copy.buffer);
    await page.goto('/');
    await chooseFile(page, copy);
    await expect(button(page, 'Show template')).toBeVisible();
    await bin(request, id);
    const check = await holdAnswer(page, '/api/templates/*');
    await button(page, 'Show template').click();
    await check.sent;
    await openRecycleBin(page);
    await restoreInBin(page, 'Offer');
    const answer = page.waitForResponse('/api/templates/*');
    check.release();
    expect((await answer).status()).toBe(404);
    await page.goBack();
    await expect(heading(page, 'Offer')).toBeVisible();
    await expect(button(page, 'Show template')).toBeVisible();
    expect(said.join(' ')).not.toContain('has just been moved');
  });
});

/** Opens a template's form in the drawer, and fills its one field. */
async function fillIn(page: Page, name: string) {
  await page.goto('/');
  await openPendingPreview(page, () =>
    page.getByRole('link', {name, exact: true}).click(),
  );
  await page.getByRole('button', {name: 'Use this template'}).click();
  await page.getByRole('textbox', {name: 'Client'}).fill('Ada Lovelace');
}

test.describe('deleted template', {tag: '@no-firefox'}, () => {
  test.use(causesErrors(errorStatus(404)));

  test('restores the template of an open form and keeps the answers', async ({
    page,
    request,
  }) => {
    const urgent = await recordUrgent(page);
    const id = await add(request, 'Invoice');
    await fillIn(page, 'Invoice');
    await bin(request, id);

    await button(page, 'Download Word file').click();
    await expect(message(page)).toContainText(
      "This template is in the recycle bin. The document can't be made. Your answers are still here.",
    );
    await expect
      .poll(() => urgent.join(' '))
      .toContain('Your answers are still here.,Restore template');
    await expectNoViolations(page);
    await button(page, 'Restore template').press('Enter');

    await expect(message(page)).toContainText(
      '"Invoice" is back. You can download your document now.',
    );
    await expect(message(page)).toBeFocused();
    await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(
      'Ada Lovelace',
    );
    const download = page.waitForEvent('download');
    await button(page, 'Download Word file').click();
    expect((await download).suggestedFilename()).toBe('Invoice.docx');
  });

  test('offers the current template first, after asking', async ({
    page,
    request,
  }) => {
    const id = await add(request, 'Invoice');
    await fillIn(page, 'Invoice');
    await bin(request, id);
    await add(request, 'Invoice', 'Newer');
    await button(page, 'Download Word file').click();
    await expect(message(page)).toContainText(
      'Another template is called "Invoice" now, and may have replaced this one.',
    );
    await expectNoViolations(page);

    await page.getByRole('link', {name: 'Open current'}).click();
    const question = page.getByRole('dialog', {name: 'Close without saving?'});
    await expect(question).toContainText(
      'Your answers in "Invoice" will be lost.',
    );
    await button(page, 'Keep editing').click();
    await expect(page.getByRole('textbox', {name: 'Client'})).toHaveValue(
      'Ada Lovelace',
    );
    await button(page, 'Restore old').click();
    await expect(message(page)).toContainText(
      'Your template is back as "Invoice (2)". Another template is called "Invoice" now.',
    );
    await expect(heading(page, 'Invoice (2)')).toBeVisible();
  });

  test('reads a restored template once on Back from its replacement', async ({
    page,
    request,
  }) => {
    const id = await add(request, 'Invoice');
    await bin(request, id);
    await add(request, 'Invoice', 'Newer');
    await page.goto(`/templates/${id}`);
    await page.getByRole('link', {name: 'Open current'}).click();
    await expect(page.getByRole('textbox', {name: 'Client'})).toBeVisible();
    await request.post(`/api/recycle-bin/${id}/restore`);

    let reads = 0;
    page.on('request', (sent) => {
      if (new URL(sent.url()).pathname === `/api/templates/${id}`) {
        reads += 1;
      }
    });
    await page.goBack();
    await expect(heading(page, 'Invoice (2)')).toBeVisible();
    expect(reads).toBe(1);
  });

  test('offers to restore at the address of a deleted template', async ({
    page,
    request,
  }) => {
    const id = await add(request, 'Invoice');
    await bin(request, id);
    await page.goto(`/templates/${id}`);
    await expect(
      heading(page, 'This template is in the recycle bin'),
    ).toBeFocused();
    await expectNoViolations(page);

    await button(page, 'Restore template').press('Enter');

    await expect(page.getByRole('textbox', {name: 'Client'})).toBeVisible();
    await expect(message(page)).toContainText('"Invoice" is back.');
    await expect(heading(page, 'Invoice')).toBeFocused();
  });
});

async function isWiderThanWindow(page: Page) {
  return page.evaluate(() => document.body.scrollWidth > window.innerWidth);
}

for (const [name, media] of [
  ['light', {colorScheme: 'light'}],
  ['dark', {colorScheme: 'dark'}],
  ['forced colors', {forcedColors: 'active'}],
] as const) {
  test(`fits the bin and its question at 320px in ${name}`, async ({
    page,
    request,
  }) => {
    const long = `${'Employment'.repeat(8)} contract`;
    await bin(request, await add(request, long));
    await page.setViewportSize({width: 320, height: 480});
    await page.emulateMedia(media);
    await page.goto('/recycle-bin');
    await expect(heading(page, long)).toBeVisible();
    await expectNoViolations(page);
    expect(await isWiderThanWindow(page)).toBe(false);

    await button(page, `Delete for good: ${long}`).click();
    for (const action of ['Cancel', 'Delete for good']) {
      await button(page, action).scrollIntoViewIfNeeded();
      await expect(button(page, action)).toBeInViewport({ratio: 1});
    }
    await expectNoViolations(page);
  });
}

test('selects a word on a double click, also after a button', async ({
  page,
  request,
}) => {
  await add(request, 'Offer');
  await add(request, 'Invoice');
  await page.goto('/');
  await button(page, 'Delete Invoice').click();
  await expect(message(page)).toBeFocused();

  await heading(page, 'Templates').dblclick();

  expect(await page.evaluate(() => window.getSelection()?.toString())).toBe(
    'Templates',
  );
});
