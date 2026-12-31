// @vitest-environment jsdom
/* Checks that no answer of a form stays behind once it is closed. */
import type {QueryClient} from '@tanstack/react-query';
import {fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  goTo,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '@/features/form/form.test-helper';

import {createQueryClient} from './query-client';

vi.mock(import('./query-client'), async (load) => {
  const actual = await load();
  return {
    createQueryClient: vi.fn<typeof createQueryClient>(
      actual.createQueryClient,
    ),
  };
});

afterEach(async () => {
  await resetApp();
  vi.restoreAllMocks();
  vi.mocked(createQueryClient).mockClear();
});

const answer = 'Ada Lovelace';

function keptBy(client: QueryClient): string {
  return JSON.stringify([
    client
      .getQueryCache()
      .getAll()
      .map(({state}) => state),
    client
      .getMutationCache()
      .getAll()
      .map(({state}) => state),
    window.location.href,
    window.history.state,
    Object.entries(localStorage),
    Object.entries(sessionStorage),
  ]);
}

function appClient(): QueryClient {
  const [made] = vi.mocked(createQueryClient).mock.results;
  if (made?.type !== 'return') {
    throw new Error('The app made no client.');
  }
  return made.value;
}

test('keeps no answer once the form is closed', async () => {
  vi.stubGlobal(
    'URL',
    class extends URL {
      static override createObjectURL = () => 'blob:document';
      static override revokeObjectURL = () => undefined;
    },
  );
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(
    () => undefined,
  );
  renderApp(library([text('Client')]), `/templates/${templateId}`);
  const field = await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(field, {target: {value: answer}});
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('Offer.docx downloaded.');
  const client = appClient();
  // The download holds them while the form is open.
  expect(keptBy(client)).toContain(answer);

  await goTo('/');

  await waitFor(() => expect(keptBy(client)).not.toContain(answer));
});

test('clears private queries on expiry', async () => {
  const person = {
    name: 'Sam',
    account_tag: 'a'.repeat(64),
    is_administrator: false,
  };
  let expired = false;
  renderApp(library([text('Client')]), `/templates/${templateId}`, () =>
    Response.json({sign_in: true, person: expired ? null : person}),
  );
  await screen.findByRole('textbox', {name: 'Client'});
  const client = appClient();
  expect(keptBy(client)).toContain('Offer');
  expired = true;
  fireEvent.focus(window);
  await screen.findByText(/Unsaved answers were lost/u);
  expect(keptBy(client).includes('Offer')).toBe(false);
});
