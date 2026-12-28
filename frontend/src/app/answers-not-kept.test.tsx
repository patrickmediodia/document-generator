// @vitest-environment jsdom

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
import {templateAddress} from '@/lib/addresses';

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
});

const answer = 'Ada Lovelace';

/** Everything that the client and the browser hold, as text. */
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
    Object.entries(localStorage),
    Object.entries(sessionStorage),
  ]);
}

/** The client that the app has made for itself. */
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
  renderApp(library([text('Client')]), templateAddress(templateId));
  const field = await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(field, {target: {value: answer}});
  fireEvent.click(screen.getByRole('button', {name: 'Download Word file'}));
  await screen.findByText('Offer.docx downloaded.');
  const client = appClient();
  // The download holds them while the form is open.
  expect(keptBy(client)).toContain(answer);

  await goTo('#/');

  await waitFor(() => expect(keptBy(client)).not.toContain(answer));
});
