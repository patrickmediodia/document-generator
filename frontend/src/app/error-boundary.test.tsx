// @vitest-environment jsdom

import {FluentProvider, webLightTheme} from '@fluentui/react-components';
import {cleanup, render, screen} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {ErrorBoundary} from './error-boundary';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function Crash(): never {
  throw new Error('Crash on purpose');
}

test('shows a way out and logs the error when rendering crashes', () => {
  const log = vi.spyOn(console, 'error').mockImplementation(() => undefined);

  render(
    <FluentProvider theme={webLightTheme}>
      <ErrorBoundary>
        <Crash />
      </ErrorBoundary>
    </FluentProvider>,
  );

  expect(
    screen.getByRole('heading', {name: 'Something went wrong'}),
  ).toBeDefined();
  expect(
    screen.getByText('Your templates are safe. Reload the page to continue.'),
  ).toBeDefined();
  expect(screen.getByRole('button', {name: 'Reload'})).toBeDefined();
  expect(String(log.mock.calls.flat())).toContain('Crash on purpose');
});
