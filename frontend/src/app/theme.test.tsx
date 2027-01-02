// @vitest-environment jsdom

import {webDarkTheme, webLightTheme} from '@fluentui/react-components';
import {act, cleanup, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {App} from './app';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {serveApi, unmountPage} from '@/lib/api-server.test-helper';

afterEach(async () => {
  await unmountPage(cleanup);
  vi.unstubAllGlobals();
});

// FluentProvider publishes its theme as CSS variables on its own element.
function appliedToken(name: string): string | undefined {
  const main = screen.getByRole('main');
  return [...document.styleSheets]
    .flatMap((sheet) => [...sheet.cssRules])
    .filter((rule) => rule instanceof CSSStyleRule)
    .filter((rule) => main.matches(`:is(${rule.selectorText}) *`))
    .map((rule) => rule.style.getPropertyValue(`--${name}`).trim())
    .find((value) => value !== '');
}

function renderApp() {
  serveApi(() => Response.json({templates: []}));
  render(<App />);
}

test.each([
  {scheme: 'light', dark: false, theme: webLightTheme},
  {scheme: 'dark', dark: true, theme: webDarkTheme},
])('uses the $scheme theme on first render', async ({dark, theme}) => {
  stubColorScheme(dark);

  renderApp();
  await screen.findByRole('main', {}, {timeout: 10_000});

  expect(appliedToken('colorNeutralBackground2')).toBe(
    theme.colorNeutralBackground2,
  );
});

test('follows a change of the system color preference', async () => {
  const colorScheme = stubColorScheme(false);
  renderApp();
  await screen.findByRole('main', {}, {timeout: 10_000});

  act(() => colorScheme.set(true));
  expect(appliedToken('colorNeutralBackground2')).toBe(
    webDarkTheme.colorNeutralBackground2,
  );

  act(() => colorScheme.set(false));
  expect(appliedToken('colorNeutralBackground2')).toBe(
    webLightTheme.colorNeutralBackground2,
  );
});

test('stops listening for preference changes when unmounted', async () => {
  const colorScheme = stubColorScheme(false);
  renderApp();
  await screen.findByRole('main', {}, {timeout: 10_000});
  expect(colorScheme.listenerCount()).toBeGreaterThan(0);

  cleanup();

  expect(colorScheme.listenerCount()).toBe(0);
});
