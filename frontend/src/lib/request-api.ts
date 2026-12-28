/* Sends a request to the API, and tells how it ended. */
import * as operations from '@/api/sdk.gen';
import type {TemplateName} from '@/api/types.gen';
import {vErrorResponse, vTemplateName} from '@/api/valibot.gen';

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

/** Every ending but data. */
export type Failure = Exclude<ApiResult<never>, {kind: 'ok'}>;

/** What every operation is called with. */
interface CallOptions {
  baseUrl: string;
  /** An answer that is not JSON is then no answer, whatever it calls itself. */
  parseAs: 'json';
  querySerializer: (query: Record<string, unknown>) => string;
  signal: AbortSignal;
}

/** What the generated client reports of a call. */
interface Answered<Answer> {
  /** The checked answer of a success. */
  data?: Answer | undefined;
  /** The body of an error, or what went wrong. */
  error?: unknown;
  response?: Response;
}

export interface ApiRequest<Answer, Data> {
  /** Calls one operation of the API, with these options. */
  send: (
    api: typeof operations,
    options: CallOptions,
  ) => Promise<Answered<Answer>>;
  /** The statuses of success. The reader sees which one came. */
  expectedStatuses: readonly number[];
  timeLimitMs: number;
  signal: AbortSignal;
  /** Reads a successful answer, giving undefined if it is unusable. */
  read: (
    answer: Answer,
    response: Response,
  ) => Data | undefined | Promise<Data | undefined>;
}

type Refusal = Extract<Failure, {kind: 'refused'}>;

/** A name that is not one is left out, and the refusal still counts. */
async function readSameName(value: unknown): Promise<TemplateName | undefined> {
  const checked = await vTemplateName['~standard'].validate(value);
  return checked.issues ? undefined : checked.value;
}

async function readRefusal(
  status: number,
  body: unknown,
): Promise<Refusal | undefined> {
  if (status < 400 || typeof body !== 'object' || body === null) {
    return undefined;
  }
  const checked = await vErrorResponse['~standard'].validate({
    ...body,
    same_name: null,
  });
  if (checked.issues) {
    return undefined;
  }
  const {code, message} = checked.value;
  const sameName = await readSameName(
    'same_name' in body ? body.same_name : undefined,
  );
  return {
    kind: 'refused',
    status,
    code,
    message,
    ...(sameName && {sameName}),
  };
}

/** The client gives an empty success to the reader without checking it. */
function isUnchecked({status, headers}: Response): boolean {
  return status !== 204 && headers.get('content-length') === '0';
}

async function exchange<Answer, Data>(
  {send, expectedStatuses, read}: ApiRequest<Answer, Data>,
  signal: AbortSignal,
): Promise<ApiResult<Data>> {
  const {data, error, response} = await send(operations, {
    baseUrl: window.location.origin,
    parseAs: 'json',
    querySerializer: (query) =>
      new URLSearchParams(
        Object.entries(query).map(([name, value]) => [name, String(value)]),
      ).toString(),
    signal,
  });
  if (!response) {
    return {kind: 'unanswered'};
  }
  if (!expectedStatuses.includes(response.status)) {
    return (await readRefusal(response.status, error)) ?? {kind: 'unanswered'};
  }
  const answer =
    data === undefined || isUnchecked(response)
      ? undefined
      : await read(data, response);
  return answer === undefined
    ? {kind: 'unanswered'}
    : {kind: 'ok', data: answer};
}

/**
 * Sends a request and reports how it ended. It never rejects. After the caller's
 * signal aborts, the only report is that the request was cancelled.
 */
export async function requestApi<Answer, Data>(
  request: ApiRequest<Answer, Data>,
): Promise<ApiResult<Data>> {
  const {signal, timeLimitMs} = request;
  const limit = new AbortController();
  // Not AbortSignal.timeout, which fake timers don't drive.
  const timer = setTimeout(() => limit.abort(), timeLimitMs);

  let result: ApiResult<Data>;
  try {
    result = await exchange(request, AbortSignal.any([signal, limit.signal]));
  } catch {
    result = {kind: 'unanswered'};
  } finally {
    clearTimeout(timer);
  }

  if (signal.aborted) {
    return {kind: 'cancelled'};
  }
  // An answer that arrives after the time limit does not count.
  return limit.signal.aborted ? {kind: 'unanswered'} : result;
}

/** A request that ended without data, thrown for whoever expects data. */
class ApiFailure extends Error {
  readonly failure: Failure;

  constructor(failure: Failure) {
    super(failure.kind);
    this.failure = failure;
  }
}

/**
 * The data of a request that ended well.
 *
 * @throws ApiFailure for any other ending.
 */
export function dataOf<Data>(result: ApiResult<Data>): Data {
  if (result.kind !== 'ok') {
    throw new ApiFailure(result);
  }
  return result.data;
}

/** How the request behind a thrown error ended. Unknown errors say nothing. */
export function failureOf(error: unknown): Failure {
  return error instanceof ApiFailure ? error.failure : {kind: 'unanswered'};
}
