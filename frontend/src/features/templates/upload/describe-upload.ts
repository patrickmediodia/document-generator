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

/** Turns how an upload ended into what to tell the person. */
export function describeUpload(
  upload: Upload,
  result: Exclude<ApiResult<UploadedTemplate>, {kind: 'cancelled'}>,
): ResultMessage {
  const {name} = upload.file;
  if (result.kind === 'ok') {
    const {summary, notices} = result.data;
    return {
      kind: 'uploaded',
      name: summary.name,
      fieldCount: summary.field_count,
      notices,
    };
  }
  if (result.kind === 'refused') {
    return failed(
      `Couldn't upload ${name}.`,
      result.message,
      fileStatuses.has(result.status)
        ? {action: 'choose', label: 'Choose another file'}
        : {action: 'retry', upload},
    );
  }
  // Sending it again could store it twice.
  return failed(
    `Couldn't confirm the upload of ${name}.`,
    'The template may have been saved. Refresh the list before you upload it again.',
    {action: 'refresh'},
  );
}
