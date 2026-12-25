import type {ApiResult} from '@/lib/request-api';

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
  {summary, notices, wasStored}: UploadedTemplate,
  afterNoAnswer: boolean,
): ResultMessage {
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
 * @param afterNoAnswer - The attempt before this one got no answer.
 */
export function describeUpload(
  upload: Upload,
  result: Exclude<ApiResult<UploadedTemplate>, {kind: 'cancelled'}>,
  afterNoAnswer: boolean,
): ResultMessage {
  const {name} = upload.file;
  if (result.kind === 'ok') {
    return stored(upload, result.data, afterNoAnswer);
  }
  if (result.kind === 'refused') {
    return failed(
      `Couldn't upload ${name}.`,
      result.message,
      fileStatuses.has(result.status)
        ? {action: 'choose', label: 'Choose another file'}
        : {action: 'retry', upload, unanswered: false},
    );
  }
  return failed(
    `Couldn't confirm the upload of ${name}.`,
    'The template may have been saved. You can try again: the same file is never stored twice.',
    {action: 'retry', upload, unanswered: true},
  );
}
