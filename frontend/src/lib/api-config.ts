/* Sets up the generated client's requests and the failures that they throw. */
import type {CreateClientConfig} from '@/api/client.gen';

import {bindWork, requestFailure} from './work-account';
import {ApiFailure, readRefusal} from './api-failure';

async function successOf(
  statuses: readonly number[],
  response: Response,
  body: ArrayBuffer,
): Promise<Response> {
  const {ok, status, headers} = response;
  if (!ok) {
    const reason: unknown = await new Response(body).json();
    throw new ApiFailure(await readRefusal(status, reason));
  }
  if (!statuses.includes(status) || (status !== 204 && body.byteLength === 0)) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return new Response(status === 204 ? null : body, {status, headers});
}

function isStream(mode: string, response: Response) {
  return mode === 'stream' && response.status === 200;
}

export function fetchWithin(
  timeLimitMs: number,
  statuses: readonly number[] = [200],
  mode: 'buffer' | 'stream' = 'buffer',
): typeof fetch {
  return async (input, init) => {
    const request = new Request(input, init);
    const work = bindWork(request);
    const limit = new AbortController();
    // Not AbortSignal.timeout, which fake timers don't drive.
    const timer = setTimeout(() => limit.abort(), timeLimitMs);
    try {
      const signal = AbortSignal.any([
        request.signal,
        limit.signal,
        ...(work ? [work.controller.signal] : []),
      ]);
      const response = await fetch(request, {
        signal,
        cache: 'no-store',
        redirect: 'error',
      });
      if (response.status === 401 && !signal.aborted) {
        work?.interrupt('ended');
      }
      if (isStream(mode, response)) {
        return response;
      }
      // Read here, so that the limit covers it. Not as a Blob: WebKit reads
      // one again through a blob: URL, which is a request of its own.
      const body = await response.arrayBuffer();
      signal.throwIfAborted();
      return await successOf(
        request.method === 'DELETE' ? [204] : statuses,
        response,
        body,
      );
    } catch (error) {
      throw requestFailure(work, request, error);
    } finally {
      clearTimeout(timer);
    }
  };
}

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
