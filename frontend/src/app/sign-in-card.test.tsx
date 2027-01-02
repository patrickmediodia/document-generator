// @vitest-environment jsdom
/* Checks the card on which people choose how to sign in. */
import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {appName} from '@/app-name.json';

import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {later} from '@/lib/api-answers.test-helper';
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
const microsoft = 'Sign in with Microsoft';
const local = `Use a ${appName} account`;

function sessionOf(account: typeof person | null, chooser = true) {
  return Response.json({
    sign_in: true,
    person: account,
    ...(chooser && {sign_in_chooser: true}),
  });
}

function open(
  address: string,
  session: () => Response | Promise<Response> = () => sessionOf(null),
) {
  stubColorScheme(false);
  window.history.replaceState(null, '', address);
  serveApi(() => Response.json({templates: []}), session);
  render(<App />);
}

test('offers both ways to sign in, in this tab', async () => {
  open('/sign-in');

  const first = await screen.findByRole('link', {name: microsoft});
  expect(
    screen
      .getAllByRole('link')
      .map((link) => [
        link.textContent,
        link.getAttribute('href'),
        link.getAttribute('target'),
      ]),
  ).toStrictEqual([
    [microsoft, '/api/session/login?method=microsoft', null],
    [local, '/api/session/login?method=local', null],
  ]);
  expect(first).toBeDefined();
  expect(screen.getByRole('heading', {level: 1, name: appName})).toBeDefined();
  expect(screen.queryByRole('banner')).toBeNull();
  expect(screen.queryByText('How it works')).toBeNull();
  expect(document.title).toBe(`Sign in - ${appName}`);
  expect(await sentRequests()).toHaveLength(0);
});

test.each([
  {shown: 'at home', address: '/', chooser: true},
  {shown: 'without the chooser', address: '/sign-in', chooser: false},
])('keeps the welcome page $shown', async ({address, chooser}) => {
  open(address, () => sessionOf(null, chooser));

  await screen.findByRole('link', {name: 'Sign in (opens a new tab)'});

  expect(screen.queryByRole('link', {name: microsoft})).toBeNull();
});

test('keeps the card while a return is checked', async () => {
  const pending = later();
  let answer = Promise.resolve(sessionOf(null));
  const session = vi.fn<() => Promise<Response>>(() => answer);
  open('/sign-in', session);
  const first = await screen.findByRole('link', {name: microsoft});
  answer = pending.answer;

  fireEvent.focus(window);
  await expect.poll(() => session.mock.calls.length).toBe(2);

  expect(screen.getByRole('link', {name: microsoft})).toBe(first);
  pending.send(sessionOf(null));
});

test('opens home for a person who is already signed in', async () => {
  open('/sign-in', () => sessionOf(person));

  await screen.findByRole('button', {name: 'Sign out'});

  expect(window.location.pathname).toBe('/');
  expect(screen.queryByRole('link', {name: microsoft})).toBeNull();
});

test('opens home once another tab has signed in', async () => {
  let account: typeof person | null = null;
  open('/sign-in', () => sessionOf(account));
  await screen.findByRole('link', {name: microsoft});
  account = person;

  fireEvent.focus(window);

  await screen.findByRole('button', {name: 'Sign out'});
  expect(window.location.pathname).toBe('/');
});

test('opens home from a card left behind when another tab signs in', async () => {
  let account: typeof person | null = null;
  open('/sign-in', () => sessionOf(account));
  await screen.findByRole('link', {name: microsoft});
  fireEvent.blur(window);
  account = person;

  const otherTab = new BroadcastChannel('document-session');
  otherTab.postMessage('changed');

  await screen.findByRole('button', {name: 'Sign out'});
  expect(window.location.pathname).toBe('/');
  otherTab.close();
});

test('leaves the address of a signed-in person without the chooser', async () => {
  open('/sign-in', () => sessionOf(person, false));

  await screen.findByRole('button', {name: 'Sign out'});

  expect(window.location.pathname).toBe('/sign-in');
});
