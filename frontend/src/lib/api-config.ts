/* Sets up the generated client's requests and the failures that they throw. */
import type {CreateClientConfig} from '@/api/client.gen';

import {bindWork, lockCutOff, requestFailure} from './work-account';
import {ApiFailure, readRefusal} from './api-failure';

type Work = Awaited<ReturnType<typeof bindWork>>;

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

interface Limits {
  statuses?: readonly number[];
  maxBytes?: number;
  /** Hands over a 200 answer unread, for the caller to follow. */
  stream?: boolean;
}

async function send(request: Request, signal: AbortSignal, work: Work) {
  const response = await fetch(request, {
    signal,
    cache: 'no-store',
    redirect: 'error',
  });
  if (response.status === 401 && !signal.aborted) {
    work?.interrupt('ended');
  }
  return response;
}

/** Tells a request that got no answer from one whose answer was refused. */
function withTransport(failure: ApiFailure, response?: Response): ApiFailure {
  return response === undefined && failure.failure.kind === 'unanswered'
    ? new TransportFailure()
    : failure;
}

export function fetchWithin(
  timeLimitMs: number,
  {statuses = [200], maxBytes, stream = false}: Limits = {},
): typeof fetch {
  const fetchBound: typeof fetch = async (input, init) => {
    const request = new Request(input, init);
    const work = await bindWork(request);
    const limit = new AbortController();
    // Not AbortSignal.timeout, which fake timers don't drive.
    const timer = setTimeout(() => limit.abort(), timeLimitMs);
    let response: Response | undefined;
    try {
      const signals = [request.signal, limit.signal];
      if (work) {
        signals.push(work.controller.signal);
      }
      const signal = AbortSignal.any(signals);
      response = await send(request, signal, work);
      if (stream && response.status === 200) {
        return response;
      }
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
      if (lockCutOff(work, request)) {
        return await fetchBound(request);
      }
      throw withTransport(requestFailure(work, request, error), response);
    } finally {
      clearTimeout(timer);
    }
  };
  return fetchBound;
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
