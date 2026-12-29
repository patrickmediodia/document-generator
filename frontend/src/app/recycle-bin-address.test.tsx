// @vitest-environment jsdom

// Loaded up front, so that no test spends its waiting time on the lazy import.
import '@/features/templates/recycle-bin/bin-page';

import {appName} from '@/app-name.json';
import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  goTo,
  library,
  renderApp,
  resetApp,
  text,
} from '@/features/form/form.test-helper';
import {noContent} from '@/features/templates/api-answers.test-helper';
import {
  hasFocus,
  standInForMovements,
} from '@/features/templates/gallery.test-helper';

afterEach(async () => {
  await resetApp();
  Reflect.deleteProperty(Element.prototype, 'animate');
});

const api = library([text('Client')]);

function renderAt(address: string) {
  return renderApp((request, init) => {
    if (request === 'GET /api/recycle-bin') {
      return Response.json({templates: []});
    }
    return request.startsWith('DELETE') ? noContent() : api(request, init);
  }, address);
}

test('asks only for the bin at its address', async () => {
  const {requests} = renderAt('/recycle-bin');

  await screen.findByRole('heading', {name: 'The recycle bin is empty.'});

  expect(document.title).toBe(`Recycle bin - ${appName}`);
  expect((await requests()).map(({path}) => path)).toStrictEqual([
    '/api/recycle-bin',
  ]);
});

test('goes to the bin from the gallery and back to More', async () => {
  vi.setSystemTime(Date.now());
  const {requests} = renderAt('/');
  fireEvent.click(await screen.findByRole('button', {name: 'More'}));
  const link = screen.getByRole('menuitem', {name: 'Recycle bin'});
  expect(link.getAttribute('href')).toBe('/recycle-bin');

  await goTo('/recycle-bin');
  await screen.findByRole('heading', {name: 'The recycle bin is empty.'});
  expect(
    screen.getByRole('link', {name: 'Templates'}).getAttribute('href'),
  ).toBe('/');
  await goTo('/');

  await waitFor(() =>
    expect(hasFocus(screen.getByRole('button', {name: 'More'}))).toBe(true),
  );
  // A quick return without a change uses the same list.
  expect(
    (await requests()).filter(({path}) => path === '/api/templates'),
  ).toHaveLength(1);
});

test('forgets the message about a deletion once the bin opens', async () => {
  standInForMovements();
  renderAt('/');
  fireEvent.click(await screen.findByRole('button', {name: /^Delete /u}));
  await screen.findByText(/is in the recycle bin\.$/u);

  // By the browser's "Forward", which presses no link of the page.
  await goTo('/recycle-bin');
  await screen.findByRole('heading', {name: 'The recycle bin is empty.'});
  await goTo('/');

  await waitFor(() =>
    expect(screen.queryByText(/is in the recycle bin\.$/u)).toBeNull(),
  );
});
