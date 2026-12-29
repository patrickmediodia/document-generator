/* Says how a request to the API ended, if not well. */
import type {TemplateName} from '@/api/types.gen';
import {vErrorResponse, vTemplateName} from '@/api/valibot.gen';

/** How a request ended without data. */
export type Failure =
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

/** What a request throws when it ends without data. */
export class ApiFailure extends Error {
  readonly failure: Failure;

  constructor(failure: Failure) {
    super(failure.kind === 'refused' ? failure.message : failure.kind);
    this.name = 'ApiFailure';
    this.failure = failure;
  }
}

/** How the request behind a thrown error ended. Unknown errors say nothing. */
export function failureOf(error: unknown): Failure {
  return error instanceof ApiFailure ? error.failure : {kind: 'unanswered'};
}

/**
 * Drops an answer whose caller has left while it was being checked.
 *
 * @throws ApiFailure if the signal has aborted.
 */
export function dropIfLeft(signal: AbortSignal): void {
  if (signal.aborted) {
    throw new ApiFailure({kind: 'cancelled'});
  }
}

/** A name that is not one is left out, and the refusal still counts. */
async function readSameName(value: unknown): Promise<TemplateName | undefined> {
  const checked = await vTemplateName['~standard'].validate(value);
  return checked.issues ? undefined : checked.value;
}

/** Reads the API's reason for refusing, if the body has one. */
export async function readRefusal(
  status: number,
  body: unknown,
): Promise<Failure> {
  if (status < 400 || typeof body !== 'object' || body === null) {
    return {kind: 'unanswered'};
  }
  const checked = await vErrorResponse['~standard'].validate({
    ...body,
    same_name: null,
  });
  if (checked.issues) {
    return {kind: 'unanswered'};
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
