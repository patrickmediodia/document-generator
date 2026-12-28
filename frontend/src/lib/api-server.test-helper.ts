/* Stands in for the API's server in tests, and records what was asked of it. */
import {act} from '@testing-library/react';
import {http, HttpResponse} from 'msw';
import {setupServer} from 'msw/node';
import type {SetupServer} from 'msw/node';

import type {paths} from '@/api-types';

/** Answers a request, named like "GET /api/templates". */
export type Api = (
  request: string,
  sent: Request,
) => Response | Promise<Response>;

/** A request that the server has received. */
export interface SentRequest {
  method: string;
  /** The path with its query. */
  path: string;
  headers: Headers;
  signal: AbortSignal;
  text: () => Promise<string>;
  bytes: () => Promise<ArrayBuffer>;
}

/** What the page may ask for. */
const operations = [
  ['get', '/api/templates'],
  ['post', '/api/templates'],
  ['get', '/api/templates/{template_id}'],
  ['delete', '/api/templates/{template_id}'],
  ['post', '/api/templates/{template_id}/documents'],
  ['post', '/api/templates/{template_id}/pdfs'],
  ['get', '/api/recycle-bin'],
  ['delete', '/api/recycle-bin/{template_id}'],
  ['post', '/api/recycle-bin/{template_id}/restore'],
] as const satisfies readonly (readonly [string, keyof paths])[];

/** Asked by this file alone, to learn what has arrived before it. */
const markerPath = '/test-marker';

// Kept from before any test fakes the timers.
const nextTurn = globalThis.setImmediate;

let server: SetupServer | undefined;
const received: SentRequest[] = [];
const unexpected: string[] = [];

function pathOf(request: Request): string {
  const {pathname, search} = new URL(request.url);
  return `${pathname}${search}`;
}

function record(request: Request): void {
  const path = pathOf(request);
  if (path === markerPath) {
    return;
  }
  const copy = request.clone();
  received.push({
    method: request.method,
    path,
    headers: request.headers,
    signal: request.signal,
    text: async () => copy.clone().text(),
    bytes: async () => copy.clone().arrayBuffer(),
  });
}

/** Starts the server, which answers the API's operations through `api`. */
export function serveApi(api: Api): void {
  async function answer({request}: {request: Request}): Promise<Response> {
    const name = `${request.method} ${pathOf(request)}`;
    try {
      const response: unknown = await api(name, request);
      if (response instanceof Response) {
        return response;
      }
      unexpected.push(`${name} got no answer from the test`);
    } catch (error) {
      unexpected.push(`${name} made the test's answer throw: ${String(error)}`);
    }
    return HttpResponse.error();
  }

  received.length = 0;
  unexpected.length = 0;
  server = setupServer(
    http.get(markerPath, () => new HttpResponse(null, {status: 204})),
    ...operations.map(([method, path]) =>
      http[method](path.replaceAll(/\{(?<name>\w+)\}/gu, ':$<name>'), answer),
    ),
  );
  server.events.on('request:start', ({request}) => record(request));
  server.listen({
    onUnhandledRequest: (request, print) => {
      unexpected.push(`${request.method} ${pathOf(request)} is not expected`);
      print.error();
    },
  });
}

/**
 * Gives the requests sent so far, in order. It first waits until the server has
 * them all and the page has had the answers that were ready, so that a check of
 * what was not sent cannot pass early.
 */
export async function sentRequests(): Promise<SentRequest[]> {
  await act(async () => {
    await fetch(markerPath);
    await new Promise((resolve) => {
      nextTurn(resolve);
    });
  });
  return [...received];
}

/**
 * Unmounts the page and stops the server. It fails the test if a request came
 * that the test did not expect.
 */
export async function closeApi(
  unmount: () => void = () => undefined,
): Promise<void> {
  if (!server) {
    unmount();
    return;
  }
  try {
    // Before, as unmounting ends the requests that are on their way.
    await sentRequests();
    unmount();
    // After, for a request that unmounting sends.
    await sentRequests();
  } finally {
    server.close();
    server = undefined;
  }
  if (unexpected.length > 0) {
    throw new Error(`Unexpected requests:\n${unexpected.join('\n')}`);
  }
}
