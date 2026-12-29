/* Says in words how an upload ended. */
import {isolated} from '@/lib/isolate-name';
import type {Failure} from '@/lib/api-failure';

import type {
  FailedUpload,
  Recovery,
  ResultMessage,
} from '../results/result-message';
import type {UploadedTemplate} from '../template-answers';
import type {Upload} from '../templates-api';

/** Statuses that say the file itself is the problem. */
const fileStatuses = new Set([413, 415, 422]);

function failed(
  title: string,
  reason: string,
  recovery: Recovery,
): FailedUpload {
  return {kind: 'uploadFailed', title, reason, recovery};
}

function stored(
  upload: Upload,
  {summary, notices, wasStored, deletedAt, sameName}: UploadedTemplate,
  afterNoAnswer: boolean,
): ResultMessage {
  if (deletedAt !== undefined) {
    return {
      kind: 'inRecycleBin',
      template: summary,
      deletedAt,
      ...(sameName && {sameName}),
      notices,
      upload,
    };
  }
  if (!wasStored) {
    return {
      kind: 'uploaded',
      name: summary.name,
      fieldCount: summary.field_count,
      notices,
    };
  }
  return afterNoAnswer
    ? {kind: 'inLibrary', template: summary, notices}
    : {kind: 'alreadyStored', template: summary, notices, upload};
}

/**
 * Turns how an upload ended into what to tell the person.
 *
 * @param afterNoAnswer - An earlier attempt to send this file got no answer, so
 *   the library may hold it from then.
 */
export function describeUpload(
  upload: Upload,
  result:
    | {kind: 'ok'; data: UploadedTemplate}
    | Exclude<Failure, {kind: 'cancelled'}>,
  afterNoAnswer: boolean,
): ResultMessage {
  const {name} = upload.file;
  if (result.kind === 'ok') {
    return stored(upload, result.data, afterNoAnswer);
  }
  if (result.kind === 'refused') {
    return failed(
      `Couldn't upload ${isolated(name)}.`,
      result.message,
      fileStatuses.has(result.status)
        ? {action: 'choose', label: 'Choose another file'}
        : // A refusal does not say what became of the unanswered attempt.
          {action: 'retry', upload, unanswered: afterNoAnswer},
    );
  }
  return failed(
    `Couldn't confirm the upload of ${isolated(name)}.`,
    'The template may have been saved. You can try again: the same file is never stored twice.',
    {action: 'retry', upload, unanswered: true},
  );
}
