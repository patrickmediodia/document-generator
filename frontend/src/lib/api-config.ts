/* Sets up the generated client's requests and the failures that they throw. */
import type {CreateClientConfig} from '@/api/client.gen';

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

export class TransportFailure extends ApiFailure {
  constructor() {
    super({kind: 'unanswered'});
  }
}

function join(chunks: readonly Uint8Array[], size: number): ArrayBuffer {
  const whole = new Uint8Array(size);
  let end = 0;
  for (const chunk of chunks) {
    whole.set(chunk, end);
    end += chunk.byteLength;
  }
  return whole.buffer;
}

async function readBody(
  response: Response,
  signal: AbortSignal,
  maxBytes?: number,
) {
  if (maxBytes === undefined || !response.body) {
    return response.arrayBuffer();
  }
  if (Number(response.headers.get('content-length')) > maxBytes) {
    void response.body.cancel().catch(() => undefined);
    throw new ApiFailure({kind: 'unanswered'});
  }
  const chunks: Uint8Array[] = [];
  let size = 0;
  // Not `new Response(stream)`: Firefox then logs an error for a cancelled read.
  await response.body.pipeTo(
    new WritableStream<Uint8Array>({
      write(chunk) {
        size += chunk.byteLength;
        if (size > maxBytes) {
          throw new ApiFailure({kind: 'unanswered'});
        }
        chunks.push(chunk);
      },
    }),
    {signal},
  );
  return join(chunks, size);
}

export function fetchWithin(
  timeLimitMs: number,
  statuses: readonly number[] = [200],
  maxBytes?: number,
): typeof fetch {
  return async (input, init) => {
    const request = new Request(input, init);
    const limit = new AbortController();
    // Not AbortSignal.timeout, which fake timers don't drive.
    const timer = setTimeout(() => limit.abort(), timeLimitMs);
    let response: Response | undefined;
    try {
      const signal = AbortSignal.any([request.signal, limit.signal]);
      response = await fetch(request, {signal});
      // Read here, so that the limit covers it. Not as a Blob: WebKit reads
      // one again through a blob: URL, which is a request of its own.
      const body = await readBody(response, signal, maxBytes);
      signal.throwIfAborted();
      return await successOf(
        request.method === 'DELETE' ? [204] : statuses,
        response,
        body,
      );
    } catch (error) {
      if (request.signal.aborted) {
        throw new ApiFailure({kind: 'cancelled'});
      }
      if (!response) {
        throw new TransportFailure();
      }
      throw error instanceof ApiFailure
        ? error
        : new ApiFailure({kind: 'unanswered'});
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
