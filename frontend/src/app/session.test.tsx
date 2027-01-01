// @vitest-environment jsdom
/* Checks that the app only opens a route for a verified session. */
import {
  within,
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {later, summary} from '@/lib/api-answers.test-helper';
import * as api from '@/api/sdk.gen';
import {ended} from '@/lib/ended.test-helper';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';

import {App} from './app';

afterEach(async () => {
  await unmountPage(cleanup);
  Reflect.deleteProperty(Element.prototype, 'animate');
  vi.unstubAllGlobals();
});

test('waits on a direct link and retries a malformed session before opening it', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/recycle-bin');
  const pending = later();
  let session = pending.answer;
  serveApi(
    () => Response.json({templates: []}),
    () => session,
  );
  render(<App />);
  await screen.findByText('Checking your session…');
  expect(await sentRequests()).toHaveLength(0);
  pending.send(Response.json({sign_in: false}));
  const retry = await screen.findByRole('button', {name: 'Check again'});
  expect(await sentRequests()).toHaveLength(0);
  session = Promise.resolve(Response.json({sign_in: false, person: null}));
  fireEvent.click(retry);
  await screen.findByRole('heading', {name: 'Recycle bin'}, {timeout: 10000});
  expect((await sentRequests()).map(({path}) => path)).toStrictEqual([
    '/api/recycle-bin',
  ]);
});

test('introduces sign-in before profile guidance, steps and download safety', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  serveApi(
    () => Response.error(),
    () => Response.json({sign_in: true, person: null}),
  );
  render(<App />);
  await screen.findByRole('link', {name: 'Sign in (opens a new tab)'});
  const main = screen.getByRole('main');
  const intro = 'Turn a template into a Word document or PDF.';
  const profile =
    'Sharing this computer? Each person needs a separate browser profile, even in a private window.';
  expect(main.textContent).toContain(`${intro}Sign in${profile}How it works`);
  expect(
    within(main)
      .getAllByRole('paragraph')
      .map((p) => p.textContent),
  ).toStrictEqual([
    intro,
    profile,
    'Browse the gallery or upload a Word template.',
    'Enter your details in the fields from the template.',
    'Choose Word to keep editing or PDF to share a finished copy.',
    'If your session ends, you lose unsaved answers. Sign in again to start at home.',
    'A file requested before an account change can finish downloading afterward. Protect your downloads folder and lock your computer when you leave.',
  ]);
});

test.each([
  ['not_allowed', /ask.*access/iu],
  ['failed', /couldn’t sign you in/iu],
  ['unavailable', /try again later/iu],
])(
  'handles %s once and never starts a private request',
  async (result, message) => {
    stubColorScheme(false);
    window.history.replaceState(null, '', `/?sign_in=${result}`);
    serveApi(
      () => Response.error(),
      () => Response.json({sign_in: true, person: null}),
    );
    render(<App />);
    const link = await screen.findByRole('link', {
      name: 'Sign in (opens a new tab)',
    });
    expect(link.getAttribute('href')).toBe('/api/session/login');
    expect(link.getAttribute('rel')).toContain('noopener');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(screen.getByRole('alert').textContent).toMatch(message);
    expect(screen.getByRole('heading', {name: 'How it works'})).toBeDefined();
    expect(window.location.search).toBe('');
    expect(await sentRequests()).toHaveLength(0);
  },
);

const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};

const path = {template_id: '6f2b7c1e-0000-4000-8000-000000000001'};
const body = {format: 'word', answers: {}} as const;
const requests = {
  gallery: () => api.listTemplates(),
  bin: () => api.listRecycleBin(),
  upload: () =>
    api.uploadTemplate({body: new Blob(), query: {filename: 'Sample.docx'}}),
  open: () => api.getTemplate({path}),
  word: () => api.createDocument({path, body}),
  pdf: () => api.createDocument({path, body: {...body, format: 'pdf'}}),
  preview: () => api.getPreview({path, headers: {'X-Preview': '1'}}),
  thumbnail: () => api.getThumbnail({path, headers: {'X-Thumbnail': '1'}}),
  delete: () => api.deleteTemplate({path}),
  restore: () => api.restoreTemplate({path}),
  purge: () => api.deleteForGood({path}),
};

test.each(Object.entries(requests))(
  'binds %s to the original account and discards work on 401',
  async (_name, send) => {
    stubColorScheme(false);
    window.history.replaceState(null, '', '/');
    let expired = false;
    serveApi(
      () =>
        expired
          ? new Response(null, {status: 401})
          : Response.json({templates: []}),
      () => Response.json({sign_in: true, person}),
    );
    render(<App />);
    await screen.findByRole(
      'heading',
      {name: 'Add your first template'},
      {timeout: 10000},
    );
    expired = true;
    await act(async () => {
      await ended<unknown>(send());
    });
    const last = (await sentRequests()).at(-1);
    const matches =
      last?.headers.get('X-Document-Account') === person.account_tag;
    expect(matches).toBe(true);
    await screen.findByRole('link', {name: /Sign in/u});
    expect(screen.getByRole('alert').textContent).toBe(
      'Your session ended. Unsaved answers were lost. Sign in again to start at home.',
    );
    expect(screen.queryByText('Add your first template')).toBeNull();
  },
);

test('stays locked on unconfirmed sign-out and retries for the original account', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  let status = 200;
  serveApi(
    (name) =>
      name === 'POST /api/session/logout'
        ? new Response(null, {status})
        : Response.json({templates: []}),
    () => Response.json({sign_in: true, person}),
  );
  render(<App />);
  const exit = await screen.findByRole('button', {name: 'Sign out'});
  fireEvent.click(exit);
  const dialog = await screen.findByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', {name: 'Sign out'}));
  const retry = await screen.findByRole('button', {name: 'Retry sign-out'});
  expect(screen.getByRole('alert').textContent).toContain('couldn’t confirm');
  expect(screen.queryByText(person.name)).toBeNull();
  fireEvent.focus(window);
  expect(screen.queryByText(person.name)).toBeNull();
  status = 204;
  fireEvent.click(retry);
  await screen.findByText(/You’re signed out/u);
  const attempts = (await sentRequests()).filter((request) =>
    request.path.endsWith('/logout'),
  );
  expect(attempts).toHaveLength(2);
  expect(
    attempts.every(
      ({headers}) => headers.get('X-Document-Account') === person.account_tag,
    ),
  ).toBe(true);
});

test('rechecks a list on resume, even if the original list was fresh', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  let reads = 0;
  serveApi(
    () => {
      reads += 1;
      return Response.json({templates: []});
    },
    () => Response.json({sign_in: true, person}),
  );
  render(<App />);
  const title = {name: 'Add your first template'};
  await screen.findByRole('heading', title, {timeout: 10000});
  expect(reads).toBe(1);
  fireEvent.focus(window);
  await screen.findByRole('heading', title, {timeout: 10000});
  await sentRequests();
  expect(reads).toBe(2);
});

test.each([
  ['/', 0],
  ['/recycle-bin', 1],
] as const)(
  'shows uploader names as text and identifies unknown uploaders on %s',
  async (route, restoreButtons) => {
    stubColorScheme(false);
    window.history.replaceState(null, '', route);
    const templates = [
      summary('Invoice'),
      {...summary('Offer'), uploaded_by: '<Alex>', may_delete: false},
    ].map((template) => ({
      ...template,
      deleted_at: template.uploaded_at,
      days_left: 7,
      size: 500,
    }));
    serveApi(
      () => Response.json({templates}),
      () => Response.json({sign_in: true, person}),
    );
    render(<App />);
    await screen.findByText('Invoice', {}, {timeout: 10000});
    expect(screen.getByText('<Alex>')).toBeDefined();
    expect(screen.getByText('Uploader unknown')).toBeDefined();
    expect(screen.queryByRole('button', {name: /Delete.*Offer/u})).toBeNull();
    expect(
      screen.getByRole('button', {name: /Delete.*Invoice/u}),
    ).toBeDefined();
    expect(
      screen.queryAllByRole('button', {name: 'Restore Offer'}),
    ).toHaveLength(restoreButtons);
    expect(screen.queryByText(/everyone.*delete them for good/iu)).toBeNull();
  },
);

test('keeps inactive work covered until verified on focus', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  const pending = later();
  let checking = false;
  serveApi(
    () => Response.json({templates: []}),
    () => (checking ? pending.answer : Response.json({sign_in: true, person})),
  );
  render(<App />);
  await screen.findByText(person.name);
  fireEvent.blur(window);
  expect(screen.queryByText(person.name)).toBeNull();
  checking = true;
  fireEvent.focus(window);
  await screen.findByText('Checking your session…');
  expect(screen.queryByText(person.name)).toBeNull();
  pending.send(Response.json({sign_in: true, person}));
  await screen.findByText(person.name);
});

test.each(['superseded', 'failed'])(
  'signals a sign-in after a %s first check',
  async (result) => {
    stubColorScheme(false);
    window.history.replaceState(null, '', '/');
    const pending = later();
    let checking = true;
    serveApi(
      () => Response.json({templates: []}),
      () =>
        checking ? pending.answer : Response.json({sign_in: true, person}),
    );
    const sibling = new BroadcastChannel('document-session');
    const changed = vi.fn<() => void>();
    sibling.onmessage = (event: MessageEvent<unknown>) => {
      if (event.data === 'changed') {
        changed();
      }
    };
    try {
      render(<App />);
      await screen.findByText('Checking your session…');
      await sentRequests();
      if (result === 'failed') {
        pending.send(Response.json({}));
        await screen.findByRole('button', {name: 'Check again'});
      }
      checking = false;
      fireEvent.focus(window);
      await screen.findByText(person.name);
      await vi.waitFor(() => expect(changed).toHaveBeenCalledOnce());
    } finally {
      sibling.close();
    }
  },
);

async function signalFromSibling(signal: string) {
  const sender = new BroadcastChannel('document-session');
  const observer = new BroadcastChannel('document-session');
  await act(async () => {
    const delivered = new Promise<void>((resolve) => {
      observer.onmessage = () => resolve();
    });
    sender.postMessage(signal);
    await delivered;
  });
  sender.close();
  observer.close();
}

test('a simultaneous sign-out and late failure cannot override confirmed sign-out', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  const logout = later();
  serveApi(
    (request) =>
      request.endsWith('/logout')
        ? logout.answer
        : Response.json({templates: []}),
    () => Response.json({sign_in: true, person}),
  );
  render(<App />);
  fireEvent.click(await screen.findByRole('button', {name: 'Sign out'}));
  const dialog = await screen.findByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', {name: 'Sign out'}));
  await screen.findByText('Signing out…');
  await signalFromSibling('leaving');
  logout.send(new Response(null, {status: 204}));
  await screen.findByText(/You’re signed out/u);
  await signalFromSibling('logoutFailed');
  expect(screen.getByText(/You’re signed out/u)).toBeDefined();
});

test('checks the replacement session after a sibling failure without signing it out', async () => {
  stubColorScheme(false);
  window.history.replaceState(null, '', '/');
  let active = person;
  serveApi(
    () => Response.json({templates: []}),
    () => Response.json({sign_in: true, person: active}),
  );
  render(<App />);
  await screen.findByText(person.name);
  await signalFromSibling('leaving');
  active = {...person, name: 'Replacement', account_tag: 'b'.repeat(64)};
  await signalFromSibling('logoutFailed');
  fireEvent.click(await screen.findByRole('button', {name: 'Check again'}));
  await screen.findByText(active.name);
  const requestsSent = await sentRequests();
  expect(requestsSent.some(({method}) => method === 'POST')).toBe(false);
  await signalFromSibling('signedOut');
  await screen.findByText(active.name);
});

test.each([
  ['Gallery', 0],
  ['Table', 1],
] as const)(
  'preserves uploader and permission details in filtered %s',
  async (view, columns) => {
    Object.assign(Element.prototype, {
      animate: () => ({cancel: vi.fn<() => void>()}),
    });
    stubColorScheme(false);
    window.history.replaceState(null, '', '/');
    const templates = [
      summary('Invoice A'),
      {...summary('Invoice B'), uploaded_by: '<Alex>', may_delete: false},
      summary('Offer'),
    ];
    serveApi(
      () => Response.json({templates}),
      () => Response.json({sign_in: true, person}),
    );
    render(<App />);
    await screen.findByText('Invoice A', {}, {timeout: 10000});
    fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'inv'}});
    fireEvent.click(screen.getByRole('button', {name: 'View, Gallery'}));
    fireEvent.click(screen.getByRole('menuitemradio', {name: view}));
    expect(
      screen.queryAllByRole('columnheader', {name: 'Uploaded by'}),
    ).toHaveLength(columns);
    expect(screen.queryByText('Offer')).toBeNull();
    expect(screen.getByText('<Alex>')).toBeDefined();
    expect(screen.getByText('Uploader unknown')).toBeDefined();
    expect(screen.queryByRole('button', {name: 'Delete Invoice B'})).toBeNull();
    expect(
      screen.getByRole('button', {name: 'Delete Invoice A'}),
    ).toBeDefined();
    expect(await sentRequests()).toHaveLength(1);
  },
);
