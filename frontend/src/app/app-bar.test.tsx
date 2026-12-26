// @vitest-environment jsdom

import {cleanup, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {appName} from '@/app-name.json';
import {stubColorScheme} from '@/components/color-scheme.test-helper';

import {App} from './app';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('names the app in its bar and in the empty gallery', async () => {
  stubColorScheme(false);
  vi.stubGlobal('fetch', () => Promise.resolve(Response.json({templates: []})));

  render(<App />);

  expect(screen.getByRole('banner').textContent).toBe(appName);
  const invitation = await screen.findByText(/finds the fields for you/u);
  expect(invitation.textContent).toContain(`page. ${appName} finds the fields`);
});
