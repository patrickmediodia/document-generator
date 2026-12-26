/* Sends a request to the API, and tells how it ended. */
import {isRecord} from './read-json';
import {readTemplateName} from './template-name';
import type {TemplateName} from './template-name';

/** How a request to the API ended. */
export type ApiResult<Data> =
  | {kind: 'ok'; data: Data}
  | {
      kind: 'refused';
      status: number;
      code: string;
      message: string;
      /** The gallery's template with the name of the refused one. */
      sameName?: TemplateName;
    }
  /** No usable answer arrived, so the API may or may not have acted. */
  | {kind: 'unanswered'}
  | {kind: 'cancelled'};

export interface ApiRequest<Data> {
  url: string;
  method: 'DELETE' | 'GET' | 'POST';
  body?: Blob | string;
  contentType?: string;
  /** The statuses of success. The reader sees which one came. */
  expectedStatuses: readonly number[];
  timeLimitMs: number;
  signal: AbortSignal;
  /** Reads a successful response, giving undefined if it is unusable. */
  readData: (response: Response) => Promise<Data | undefined>;
}

type Refusal = Extract<ApiResult<never>, {kind: 'refused'}>;

async function readRefusal(response: Response): Promise<Refusal | undefined> {
  if (response.status < 400) {
    return undefined;
  }
  const body: unknown = await response.json();
  if (
    !isRecord(body) ||
    typeof body.code !== 'string' ||
    typeof body.message !== 'string'
  ) {
    return undefined;
  }
  const {code, message} = body;
  const sameName = readTemplateName(body.same_name);
  return {
    kind: 'refused',
    status: response.status,
    code,
    message,
    ...(sameName && {sameName}),
  };
}

async function exchange<Data>(
  {url, method, body, contentType, ...request}: ApiRequest<Data>,
  signal: AbortSignal,
): Promise<ApiResult<Data>> {
  const response = await fetch(url, {
    method,
    signal,
    ...(body !== undefined && {body}),
    ...(contentType !== undefined && {
      headers: {'content-type': contentType},
    }),
  });
  if (!request.expectedStatuses.includes(response.status)) {
    return (await readRefusal(response)) ?? {kind: 'unanswered'};
  }
  const data = await request.readData(response);
  return data === undefined ? {kind: 'unanswered'} : {kind: 'ok', data};
}

/**
 * Sends a request and reports how it ended. It never rejects. After the caller's
 * signal aborts, the only report is that the request was cancelled.
 */
export async function requestApi<Data>(
  request: ApiRequest<Data>,
): Promise<ApiResult<Data>> {
  const {signal, timeLimitMs} = request;
  const exchangeController = new AbortController();
  function abort() {
    exchangeController.abort();
  }
  const timer = setTimeout(abort, timeLimitMs);
  signal.addEventListener('abort', abort);

  let result: ApiResult<Data>;
  try {
    result = await exchange(request, exchangeController.signal);
  } catch {
    result = {kind: 'unanswered'};
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', abort);
  }

  if (signal.aborted) {
    return {kind: 'cancelled'};
  }
  // An answer that arrives after the time limit does not count.
  return exchangeController.signal.aborted ? {kind: 'unanswered'} : result;
}
