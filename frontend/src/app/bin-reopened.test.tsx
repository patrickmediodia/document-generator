// @vitest-environment jsdom
/* Checks what the recycle bin shows when it is opened again. */
import {screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {later} from '@/features/templates/api-answers.test-helper';
import {
  goTo,
  listResponse,
  renderApp,
  resetApp,
  templateId,
  text,
} from '@/features/form/form.test-helper';

afterEach(resetApp);

function binOf(...names: string[]) {
  return Response.json({
    templates: names.map((name) => ({
      id: templateId,
      name,
      may_delete: true,
      uploaded_by: null,
      deleted_at: '2026-12-02T12:00:00Z',
      days_left: 7,
      size: 7,
      sha256: 'ab'.repeat(32),
    })),
  });
}

function row(name: string) {
  return screen.queryByRole('heading', {level: 2, name});
}

test('opens with the rows that it had, while it asks for new ones', async () => {
  const held = later();
  let asked = 0;
  const {requests} = renderApp(async (request) => {
    if (request === 'GET /api/templates') {
      return listResponse([text('Name')]);
    }
    asked += 1;
    return asked === 1 ? binOf('Invoice') : held.answer;
  }, '/recycle-bin');
  await screen.findByRole('heading', {level: 2, name: 'Invoice'});
  await goTo('/');
  await screen.findByRole('link', {name: 'Offer'});

  vi.setSystemTime(Date.now() + 6000);
  await goTo('/recycle-bin');
  await screen.findByRole('heading', {level: 1, name: 'Recycle bin'});

  expect(row('Invoice')).not.toBeNull();
  expect(screen.queryByText('Loading the recycle bin…')).toBeNull();
  expect(
    (await requests()).filter(({path}) => path === '/api/recycle-bin'),
  ).toHaveLength(2);
  held.send(binOf('Lease'));
  await screen.findByRole('heading', {level: 2, name: 'Lease'});
  expect(row('Invoice')).toBeNull();
});
