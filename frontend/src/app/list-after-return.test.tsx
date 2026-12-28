// @vitest-environment jsdom

import {act, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {later} from '@/features/templates/api-answers.test-helper';
import {hasFocus} from '@/features/templates/gallery.test-helper';
import {
  goTo,
  listResponse,
  renderApp,
  resetApp,
  templateId,
  templateResponse,
  text,
} from '@/features/form/form.test-helper';
import {recycleBinAddress, templateAddress} from '@/lib/addresses';

afterEach(resetApp);

const fields = [text('Name')];
const address = templateAddress(templateId);

/** A library whose list comes from the answer, asked for the nth time. */
function renderWith(list: (asked: number) => Promise<Response>, at = '') {
  let asked = 0;
  return renderApp(async (request) => {
    if (request === 'GET /api/templates') {
      asked += 1;
      return list(asked);
    }
    if (request === 'GET /api/recycle-bin') {
      return Response.json({templates: []});
    }
    return templateResponse(fields);
  }, at);
}

async function sentLists(requests: ReturnType<typeof renderApp>['requests']) {
  return (await requests()).filter(({path}) => path === '/api/templates');
}

async function formHeading() {
  return screen.findByRole('heading', {level: 1, name: 'Offer'});
}

/** Hides the tab and shows it again, as the browser does. */
async function returnToTab() {
  await act(async () => {
    for (const state of ['hidden', 'visible'] as const) {
      vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state);
      document.dispatchEvent(new Event('visibilitychange', {bubbles: true}));
    }
    await Promise.resolve();
  });
}

test('closing a form asks for the list again', async () => {
  const {requests} = renderWith((asked) =>
    Promise.resolve(listResponse(fields, asked === 1 ? 'Offer' : 'Offer (2)')),
  );
  await screen.findByRole('link', {name: 'Offer'});
  await goTo(address);
  await formHeading();

  await goTo('#/');

  await expect(
    screen.findByRole('link', {name: 'Offer (2)'}),
  ).resolves.toBeDefined();
  expect(await sentLists(requests)).toHaveLength(2);
});

test('closing a form gives up a first list that is still loading', async () => {
  const held = later();
  const {requests} = renderWith(
    async (asked) => (asked === 1 ? held.answer : listResponse(fields)),
    address,
  );
  await formHeading();

  await goTo('#/');

  await screen.findByRole('link', {name: 'Offer'});
  const sent = await sentLists(requests);
  expect(sent.map(({signal}) => signal.aborted)).toStrictEqual([true, false]);
});

test('a gallery that was never shown asks once on the way there', async () => {
  const {requests} = renderWith(
    () => Promise.resolve(listResponse(fields)),
    recycleBinAddress,
  );
  await screen.findByText('The recycle bin is empty.');

  await goTo('#/');

  await screen.findByRole('link', {name: 'Offer'});
  expect(await sentLists(requests)).toHaveLength(1);
});

test('a later list moves no focus back to the closed form', async () => {
  const {requests} = renderWith(() => Promise.resolve(listResponse(fields)));
  await screen.findByRole('link', {name: 'Offer'});
  await goTo(address);
  await formHeading();
  await goTo('#/');
  const link = await screen.findByRole('link', {name: 'Offer'});
  await waitFor(() => expect(hasFocus(link)).toBe(true));
  act(() => link.blur());

  await returnToTab();

  expect(await sentLists(requests)).toHaveLength(3);
  await act(
    async () =>
      new Promise<void>((resolve) => {
        requestAnimationFrame(() => resolve());
      }),
  );
  expect(hasFocus(document.body)).toBe(true);
});
