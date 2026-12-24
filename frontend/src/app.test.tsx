// @vitest-environment jsdom

import {cleanup, render, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';

import {App} from './app';
import {stubColorScheme} from './color-scheme.test-helper';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderWithHealthCheck(respond: () => Response) {
  stubColorScheme(false);
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    if (url !== '/api/health' || (init?.method ?? 'GET') !== 'GET') {
      throw new Error(`Unexpected request to ${url}`);
    }
    return Promise.resolve().then(respond);
  });
  render(<App />);
}

test('shows checking until the API confirms it is healthy', async () => {
  renderWithHealthCheck(() => Response.json({status: 'ok'}));

  expect(screen.getByRole('status').textContent).toBe(
    'Checking the API connection…',
  );
  await waitFor(() => {
    expect(screen.getByRole('status').textContent).toBe('API connected.');
  });
});

test.each([
  {
    failure: 'the network request fails',
    respond: () => {
      throw new TypeError('Failed to fetch');
    },
  },
  {
    failure: 'the server returns an error with a healthy payload',
    respond: () => Response.json({status: 'ok'}, {status: 503}),
  },
  {
    failure: 'a successful response omits the status',
    respond: () => Response.json({}),
  },
  {
    failure: 'a successful response is not an object',
    respond: () => Response.json(null),
  },
  {
    failure: 'the response body is malformed JSON',
    respond: () => new Response('invalid JSON'),
  },
  {
    failure: 'a successful response reports an unexpected status',
    respond: () => Response.json({status: 'unknown'}),
  },
])('shows unavailable when $failure', async ({respond}) => {
  renderWithHealthCheck(respond);

  await waitFor(() => {
    expect(screen.getByRole('status').textContent).toBe(
      'API unavailable. Start the backend and reload this page.',
    );
  });
});
