// @vitest-environment jsdom
/* Checks that the browser's tab names each session page. */
import {fireEvent, screen, within} from '@testing-library/react';
import {afterEach, expect, test} from 'vitest';

import {appName} from '@/app-name.json';
import {
  library,
  renderApp,
  resetApp,
  templateId,
  text,
} from '@/features/form/form.test-helper';
import {later} from '@/lib/api-answers.test-helper';

afterEach(resetApp);

const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};
function signedIn() {
  return Response.json({sign_in: true, person});
}

function signedOut() {
  return Response.json({sign_in: true, person: null});
}

function named(page: string) {
  return `${page} - ${appName}`;
}

async function expectTitle(title: string) {
  await expect.poll(() => document.title, {timeout: 4000}).toBe(title);
}

/** A form that is open under a session whose next answers can be replaced. */
async function openForm() {
  let session: () => Response | Promise<Response> = signedIn;
  renderApp(library([text('Name')]), `/templates/${templateId}`, () =>
    session(),
  );
  await expectTitle(named('Offer'));
  return (next: typeof session) => {
    session = next;
  };
}

test.each(['', '?sign_in=not_allowed'])(
  'names the sign-in page at /%s',
  async (query) => {
    renderApp(library([]), `/${query}`, signedOut);
    await screen.findByRole('link', {name: /Sign in/u});
    await expect
      .poll(() => document.title, {timeout: 4000})
      .toBe(named('Sign in'));
  },
);

test('keeps the template’s name out while the form is covered', async () => {
  const answer = await openForm();
  const check = later();
  answer(() => check.answer);
  fireEvent.blur(window);
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Checking your session'));
  fireEvent.focus(window);
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Checking your session'));
  check.send(signedIn());
  await expect.poll(() => document.title, {timeout: 4000}).toBe(named('Offer'));
});

test('names the failed check, and the form again after a retry', async () => {
  const answer = await openForm();
  answer(() => Response.error());
  fireEvent.focus(window);
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Couldn’t check your session'));
  answer(signedIn);
  fireEvent.click(screen.getByRole('button', {name: 'Check again'}));
  await expect.poll(() => document.title, {timeout: 4000}).toBe(named('Offer'));
});

test('names the sign-in page after expiry, and the app after sign-in', async () => {
  const answer = await openForm();
  answer(signedOut);
  fireEvent.focus(window);
  await screen.findByRole('link', {name: /Sign in/u});
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Sign in'));
  answer(signedIn);
  fireEvent.focus(window);
  await expect.poll(() => document.title, {timeout: 4000}).toBe(appName);
});

test('names each step of a sign-out that first fails', async () => {
  const logout = later();
  let {answer} = logout;
  renderApp(
    (request) =>
      request === 'POST /api/session/logout'
        ? answer
        : Response.json({templates: []}),
    '',
    signedIn,
  );
  fireEvent.click(await screen.findByRole('button', {name: 'Sign out'}));
  const dialog = await screen.findByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', {name: 'Sign out'}));
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Signing out'));
  logout.send(new Response(null, {status: 200}));
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Sign-out failed'));
  answer = Promise.resolve(new Response(null, {status: 204}));
  fireEvent.click(screen.getByRole('button', {name: 'Retry sign-out'}));
  await screen.findByText(/You’re signed out/u);
  await expect
    .poll(() => document.title, {timeout: 4000})
    .toBe(named('Sign in'));
});
