// @vitest-environment jsdom
/* Checks that no answer of a form stays behind once it is closed. */
import type {QueryClient} from '@tanstack/react-query';
import {act, fireEvent, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {
  goTo,
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '@/features/form/form.test-helper';
import {formTemplateQuery} from '@/features/form/form-template-query';
import {holdsAnswers} from '@/lib/answers-at-risk';
import {person} from '@/lib/session.test-helper';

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

test('lets go of the form and its answers when the session ends', async () => {
  let found: typeof person | null = person;
  const address = `/templates/${templateId}`;
  renderApp(library([text('Client')]), address, () =>
    Response.json({sign_in: true, person: found}),
  );
  const field = await screen.findByRole('textbox', {name: 'Client'});
  fireEvent.change(field, {target: {value: answer}});
  found = null;
  fireEvent.focus(window);
  await screen.findByRole('link', {name: /^Sign in/u});

  window.history.replaceState(null, '', address);

  expect(holdsAnswers()).toBe(false);
});

test('clears private queries on expiry', async () => {
  let expired = false;
  renderApp(library([text('Client')]), `/templates/${templateId}`, () =>
    Response.json({sign_in: true, person: expired ? null : person}),
  );
  await screen.findByRole('textbox', {name: 'Client'});
  const client = appClient();
  expect(keptBy(client)).toContain('Offer');
  expired = true;
  fireEvent.focus(window);
  await screen.findByText(/unsaved answers were lost/u);
  expect(keptBy(client)).not.toContain('Offer');
});

function foundOnReturn(found: typeof person | null) {
  return (answerWith: (next: () => Response) => void) => {
    answerWith(() => Response.json({sign_in: true, person: found}));
    fireEvent.focus(window);
  };
}

const endings = {
  expiry: foundOnReturn(null),
  'another account': foundOnReturn({...person, account_tag: 'b'.repeat(64)}),
  'a sign-out': () => {
    const sibling = new BroadcastChannel('document-session');
    sibling.postMessage('leaving');
    sibling.close();
  },
};

test.each(Object.entries(endings))(
  'drops the template that a failed check had hidden, at %s',
  async (_name, end) => {
    let session: () => Response = () => Response.json({sign_in: true, person});
    renderApp(library([text('Client')]), `/templates/${templateId}`, () =>
      session(),
    );
    await screen.findByRole('textbox', {name: 'Client'});
    const client = appClient();
    session = () => Response.error();
    fireEvent.focus(window);
    await screen.findByRole('button', {name: 'Check again'});
    expect(keptBy(client)).toContain('Client');

    end((next) => {
      session = next;
    });

    await waitFor(() => expect(keptBy(client)).not.toContain('Client'));
  },
);

test('drops the template of a closed form once it has stayed unused', async () => {
  vi.useFakeTimers({shouldAdvanceTime: true});
  renderApp(library([text('Client')]), `/templates/${templateId}`);
  await screen.findByRole('textbox', {name: 'Client'});
  const client = appClient();
  const kept = formTemplateQuery(templateId);
  function find() {
    return client.getQueryCache().find({queryKey: kept.queryKey});
  }

  await goTo('/');
  await waitFor(() =>
    expect(
      screen.queryByRole('textbox', {name: 'Client', hidden: true}),
    ).toBeNull(),
  );
  await act(() => vi.advanceTimersByTimeAsync(6 * 60_000));

  expect(find()).toBeUndefined();
});
