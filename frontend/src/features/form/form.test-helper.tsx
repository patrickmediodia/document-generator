/* Renders the whole application against a fake API with one template. */
// Loaded up front, so that no test spends its waiting time on the lazy import.
import '@/features/form/form-page';

import {act, cleanup, configure, render} from '@testing-library/react';
import {vi} from 'vitest';
import type {Mock} from 'vitest';

import {App} from '@/app/app';
import {stubColorScheme} from '@/components/color-scheme.test-helper';
import {
  sentRequests,
  serveApi,
  unmountPage,
} from '@/lib/api-server.test-helper';
import type {Api} from '@/lib/api-server.test-helper';

export const templateId = '6f2b7c1e-0000-4000-8000-000000000001';

const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

type Field = Record<string, unknown>;

export function text(label: string, occurrences = 1): Field {
  const id = `name:${label}`;
  return {id, label, occurrences, type: 'text', start: ''};
}

export function date(label: string): Field {
  return {
    id: `name:${label}`,
    label,
    occurrences: 1,
    type: 'date',
    date_format: null,
    start: '',
  };
}

export function choice(
  label: string,
  allowsOther: boolean,
  ...options: string[]
): Field {
  return {
    id: `name:${label}`,
    label,
    occurrences: 1,
    type: 'choice',
    allows_other: allowsOther,
    options: options.map((option) => ({label: option, value: option})),
    start: '',
  };
}

export function checkbox(label: string, checked = false): Field {
  const id = `name:${label}`;
  const box = {id, label, occurrences: 1, type: 'checkbox'};
  return {...box, checked, differs: false};
}

export function templateResponse(fields: Field[], name = 'Offer'): Response {
  return Response.json({
    id: templateId,
    name,
    may_delete: true,
    uploaded_by: null,
    uploaded_at: '2026-12-20T12:00:00Z',
    sha256: 'ab'.repeat(32),
    fields,
    notices: [],
  });
}

export function listResponse(fields: Field[], name = 'Offer'): Response {
  return Response.json({
    templates: [
      {
        id: templateId,
        name,
        may_delete: true,
        uploaded_by: null,
        uploaded_at: '2026-12-20T12:00:00Z',
        sha256: 'ab'.repeat(32),
        field_count: fields.length,
      },
    ],
  });
}

export function documentResponse(body = 'bytes'): Response {
  return new Response(body, {headers: {'content-type': wordType}});
}

/** The API of a library that holds one template with these fields. */
export function library(
  fields: Field[],
  makeDocument: (sent: Request) => Response | Promise<Response> = () =>
    documentResponse(),
): Api {
  return (request, sent) => {
    if (request === 'GET /api/templates') {
      return listResponse(fields);
    }
    if (request === `GET /api/templates/${templateId}`) {
      return templateResponse(fields);
    }
    if (request === `POST /api/templates/${templateId}/documents`) {
      return makeDocument(sent);
    }
    throw new Error(`No answer for ${request}`);
  };
}

interface Page {
  announce: Mock<(message: string) => void>;
  requests: typeof sentRequests;
}

/** Goes to an address, as a link or the Back button does. */
export async function goTo(address: string): Promise<void> {
  await act(async () => {
    // Let the router write any address queued by the previous action.
    await Promise.resolve();
    // A browser traversal, unlike history.pushState, goes through blockers.
    History.prototype.pushState.call(
      window.history,
      {
        __TSR_index: window.history.length,
        __TSR_key: String(window.history.length),
      },
      '',
      address,
    );
    window.dispatchEvent(new PopStateEvent('popstate'));
    await Promise.resolve();
  });
}

export function renderApp(
  api: Api,
  address = '',
  session?: () => Response | Promise<Response>,
): Page {
  stubColorScheme(false);
  // Queries are slow with the gallery and the drawer both on the page, and
  // slower while other test files run.
  configure({asyncUtilTimeout: 10_000});
  const announce = vi.fn<(message: string) => void>();
  Object.assign(document, {ariaNotify: announce});
  // As in browsers that answer a scroll with a promise.
  vi.stubGlobal(
    'scrollTo',
    vi.fn<() => Promise<void>>(async () => {
      /* Nothing scrolls. */
    }),
  );
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn<() => void>();
      unobserve = vi.fn<() => void>();
      disconnect = vi.fn<() => void>();
    },
  );
  Object.assign(Element.prototype, {
    scrollIntoView: vi.fn<Element['scrollIntoView']>(),
  });
  serveApi(api, session);
  window.history.replaceState(
    {__TSR_index: window.history.length - 1, __TSR_key: 'start'},
    '',
    address === '' ? '/' : address,
  );
  render(<App />);
  return {announce, requests: sentRequests};
}

export async function resetApp(): Promise<void> {
  await unmountPage(cleanup);
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
