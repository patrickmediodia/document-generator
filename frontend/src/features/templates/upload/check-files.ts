/* Refuses, before any request, what the API would refuse for sure. */
import {isolated} from '@/lib/isolate-name';

import type {FailedUpload} from '../results/result-message';
import type {Upload, WordContentType} from '../templates-api';

/** The API's own limit. */
const maxBytes = 10 * 1024 * 1024;

const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml';

/** The content type to upload a file with, judged by its name alone. */
function wordContentType(fileName: string): WordContentType | undefined {
  const name = fileName.toLowerCase();
  if (name.endsWith('.docx')) {
    return `${wordType}.document`;
  }
  return name.endsWith('.dotx') ? `${wordType}.template` : undefined;
}

function refused(
  what: string,
  reason: string,
  label: 'Choose a file' | 'Choose another file' = 'Choose another file',
): {refused: FailedUpload} {
  return {
    refused: {
      kind: 'uploadFailed',
      title: `Couldn't upload ${what}.`,
      reason,
      recovery: {action: 'choose', label},
    },
  };
}

/** Takes the one file to upload, or says why nothing can be. */
export function checkFiles(
  files: readonly [File, ...File[]],
): {upload: Upload} | {refused: FailedUpload} {
  const [file, ...others] = files;
  if (others.length > 0) {
    return refused(
      `${files.length} files`,
      'Upload one file at a time.',
      'Choose a file',
    );
  }
  const contentType = wordContentType(file.name);
  const name = isolated(file.name);
  if (contentType === undefined) {
    return refused(
      name,
      'Only Word files ending in .docx or .dotx can be uploaded. For another Word format, save a copy as .docx first.',
    );
  }
  if (file.size > maxBytes) {
    return refused(
      name,
      'The file is over 10 MB. Reduce its size, for example by compressing its pictures in Word.',
    );
  }
  return {upload: {file, contentType}};
}
