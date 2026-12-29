/*
 * Sets up the generated client: where it sends, how long it waits, and what it
 * throws when a request ends without data.
 */
import type {CreateClientConfig} from '@/api/client.gen';

import {ApiFailure, readRefusal} from './api-failure';

/** Only a deletion is answered without content. */
function isEmpty(method: string, status: number, body: ArrayBuffer): boolean {
  return status === 204 ? method !== 'DELETE' : body.byteLength === 0;
}

/**
 * A successful answer with all of its body, or else the failure that it is.
 *
 * @throws ApiFailure for a refusal, or for a success without content.
 */
async function successOf(
  method: string,
  response: Response,
  body: ArrayBuffer,
): Promise<Response> {
  const {ok, status, headers} = response;
  if (!ok) {
    const reason: unknown = await new Response(body).json();
    throw new ApiFailure(await readRefusal(status, reason));
  }
  if (isEmpty(method, status, body)) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return new Response(status === 204 ? null : body, {status, headers});
}

/** A `fetch` that waits this long for the whole answer. */
export function fetchWithin(timeLimitMs: number): typeof fetch {
  return async (input, init) => {
    const request = new Request(input, init);
    const limit = new AbortController();
    // Not AbortSignal.timeout, which fake timers don't drive.
    const timer = setTimeout(() => limit.abort(), timeLimitMs);
    try {
      const response = await fetch(request, {
        signal: AbortSignal.any([request.signal, limit.signal]),
      });
      // Read here, so that the limit covers it. Not as a Blob: WebKit reads
      // one again through a blob: URL, which is a request of its own.
      const body = await response.arrayBuffer();
      // An answer that comes after either does not count.
      request.signal.throwIfAborted();
      limit.signal.throwIfAborted();
      return await successOf(request.method, response, body);
    } catch (error) {
      if (request.signal.aborted) {
        throw new ApiFailure({kind: 'cancelled'});
      }
      throw error instanceof ApiFailure
        ? error
        : new ApiFailure({kind: 'unanswered'});
    } finally {
      clearTimeout(timer);
    }
  };
}

/** The generated client calls this once, to learn its settings. */
export const createClientConfig: CreateClientConfig = (config) => ({
  ...config,
  baseUrl: window.location.origin,
  // An answer that is not JSON is then no answer, whatever it calls itself.
  parseAs: 'json',
  fetch: fetchWithin(10_000),
  // A caller that forgets it must not take a failure for an answer.
  throwOnError: true,
  querySerializer: (query) =>
    new URLSearchParams(
      Object.entries(query).map(([name, value]) => [name, String(value)]),
    ).toString(),
});
