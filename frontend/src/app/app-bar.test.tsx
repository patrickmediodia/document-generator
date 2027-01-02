// @vitest-environment jsdom

import {cleanup, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {appName} from '@/app-name.json';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {serveApi, unmountPage} from '@/lib/api-server.test-helper';

import {App} from './app';

afterEach(async () => {
  await unmountPage(cleanup);
  vi.unstubAllGlobals();
});

test('names the app in its bar and in the empty gallery', async () => {
  stubColorScheme(false);
  serveApi(() => Response.json({templates: []}));

  render(<App />);

  expect(screen.getByRole('banner').textContent).toBe(appName);
  const invitation = await screen.findByText(
    /finds the fields for you/u,
    {},
    {timeout: 10_000},
  );
  expect(invitation.textContent).toContain(`page. ${appName} finds the fields`);
});
