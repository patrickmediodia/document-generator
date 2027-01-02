// @vitest-environment jsdom
/* Checks what a list says of each template's uploader, and offers to do. */
import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {summary} from '@/lib/api-answers.test-helper';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';
import {signedIn} from '@/lib/session.test-helper';

import {App} from './app';

afterEach(async () => {
  await unmountPage(cleanup);
  Reflect.deleteProperty(Element.prototype, 'animate');
  vi.unstubAllGlobals();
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
    serveApi(() => Response.json({templates}), signedIn);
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
    expect(
      screen.queryAllByText(/ Anyone can restore them\. Only the uploader /u),
    ).toHaveLength(restoreButtons);
  },
);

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
      {...summary('Offer'), uploaded_by: 'Sam'},
    ];
    serveApi(() => Response.json({templates}), signedIn);
    render(<App />);
    await screen.findByText('Invoice A', {}, {timeout: 10000});
    fireEvent.change(screen.getByRole('searchbox'), {target: {value: 'inv'}});
    fireEvent.click(screen.getByRole('button', {name: 'View, Gallery'}));
    fireEvent.click(screen.getByRole('menuitemradio', {name: view}));
    expect(
      screen.queryAllByRole('columnheader', {name: 'Uploaded by'}),
    ).toHaveLength(columns);
    expect(screen.queryByRole('link', {name: 'Offer'})).toBeNull();
    expect(screen.getByText('<Alex>')).toBeDefined();
    expect(
      screen.getByText(view === 'Table' ? 'Unknown' : 'Uploader unknown'),
    ).toBeDefined();
    const shownUploaders = screen.queryAllByText(/Uploaded by/u, {
      ignore: '[hidden] *',
    });
    expect(shownUploaders).toHaveLength(view === 'Table' ? 3 : 1);
    expect(screen.queryByRole('button', {name: 'Delete Invoice B'})).toBeNull();
    expect(
      screen.getByRole('button', {name: 'Delete Invoice A'}),
    ).toBeDefined();
    expect(await sentRequests()).toHaveLength(1);
  },
);
