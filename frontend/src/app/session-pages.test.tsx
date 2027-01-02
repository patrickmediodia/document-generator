// @vitest-environment jsdom
/* Checks what the pages shown instead of the work say and offer. */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {refusal} from '@/lib/api-answers.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';

import {App} from './app';

afterEach(async () => {
  await unmountPage(cleanup);
  vi.unstubAllGlobals();
});

const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};
const stillOut = 'You’re not signed in yet. Select Sign in to try again.';

function sessionOf(account: typeof person | null) {
  return Response.json({sign_in: true, person: account});
}

function open(
  session: () => Response,
  api: (name: string) => Response = () => Response.json({templates: []}),
  address = '/',
) {
  stubColorScheme(false);
  window.history.replaceState(null, '', address);
  serveApi(api, session);
  render(<App />);
}

/** Waits until the session has been asked for this many times, and drawn. */
async function checked(session: () => Response, times: number) {
  await expect.poll(() => vi.mocked(session).mock.calls.length).toBe(times);
  await sentRequests();
}

test('keeps the sign-in help, Check again and focus through a check', async () => {
  const session = vi.fn<() => Response>(() => sessionOf(null));
  open(session);
  const signIn = await screen.findByRole('link', {name: /Sign in/u});
  fireEvent.click(signIn);
  const again = screen.getByRole('button', {name: 'Check again'});
  again.focus();

  fireEvent.focus(window);
  await checked(session, 2);
  fireEvent.click(again);
  await checked(session, 3);

  expect(
    screen.getByText(
      'Finish in the new tab. If it didn’t open, allow new tabs and try again.',
    ),
  ).toBeDefined();
  expect(screen.getByRole('button', {name: 'Check again'})).toBe(again);
  expect(again.matches(':focus')).toBe(true);
  await screen.findByText(stillOut);
});

test('replaces the ended-session warning once Check again finds nobody', async () => {
  let account: typeof person | null = person;
  open(() => sessionOf(account));
  await screen.findByRole('button', {name: 'Sign out'});
  account = null;
  fireEvent.focus(window);
  await screen.findByText(/You’ve been signed out/u);

  fireEvent.click(screen.getByRole('button', {name: 'Check again'}));

  await screen.findByText(
    'You’re not signed in yet. Any unsaved answers were lost. Select Sign in to try again.',
  );
  expect(screen.queryByText(/You’ve been signed out/u)).toBeNull();
});

test('keeps why a sign-in was refused after Check again', async () => {
  const session = vi.fn<() => Response>(() => sessionOf(null));
  open(session, undefined, '/?sign_in=not_allowed');
  fireEvent.click(await screen.findByRole('button', {name: 'Check again'}));
  await checked(session, 2);

  expect(screen.getByRole('alert').textContent).toContain(
    'This account doesn’t have access. Ask your administrator.',
  );
});

async function signOut() {
  fireEvent.click(await screen.findByRole('button', {name: 'Sign out'}));
  const dialog = await screen.findByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', {name: 'Sign out'}));
}

test('says what signing out does before it does it', async () => {
  open(() => sessionOf(person));

  fireEvent.click(await screen.findByRole('button', {name: 'Sign out'}));

  const {textContent} = await screen.findByRole('dialog');
  expect(textContent).toContain(
    'Signed in as Sam. Unsaved answers in all open tabs will be lost.',
  );
  expect(textContent).toContain(
    'You’ll stay signed in to your work account. On a shared computer, sign out there too, then close the browser.',
  );
});

test('keeps the signed-out notice after a return', async () => {
  let account: typeof person | null = person;
  const session = vi.fn<() => Response>(() => sessionOf(account));
  open(session, (name) =>
    name.endsWith('/logout')
      ? new Response(null, {status: 204})
      : Response.json({templates: []}),
  );
  await signOut();
  await screen.findByText(/You’re signed out/u);
  account = null;

  fireEvent.focus(window);
  await checked(session, 2);

  expect(screen.getByText(/You’re signed out/u)).toBeDefined();
});

test('ends a sign-out retry when another account has taken the session', async () => {
  let account = person;
  let status = 500;
  open(
    () => sessionOf(account),
    (name) => {
      if (!name.endsWith('/logout')) {
        return Response.json({templates: []});
      }
      return status === 500
        ? new Response(null, {status})
        : refusal(status, 'Account changed.', 'account_changed');
    },
  );
  await signOut();
  const retry = await screen.findByRole('button', {name: 'Try again'});
  account = {...person, name: 'Alex', account_tag: 'b'.repeat(64)};
  status = 403;

  fireEvent.click(retry);

  expect(await screen.findByRole('button', {name: 'Sign out'})).toBeDefined();
  expect(screen.getByText('Alex')).toBeDefined();
});

test('shows why the server refused the check', async () => {
  const reason = 'Open the app at localhost and try again.';
  open(() => refusal(403, reason, 'request_not_allowed'));

  expect((await screen.findByRole('alert')).textContent).toContain(reason);
});
