/* The requests the form makes. */
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';

import type {Answers} from './answers';
import {readFormTemplate} from './form-template';
import type {FormTemplate} from './form-template';

/** The kinds of file that a form can be downloaded as. */
export type DocumentFormat = 'word' | 'pdf';

/** How each kind is asked for, and what comes back. */
const documentRequests = {
  word: {
    operation: 'createDocument',
    mediaType:
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  },
  pdf: {operation: 'createPdf', mediaType: 'application/pdf'},
} as const satisfies Record<
  DocumentFormat,
  {operation: string; mediaType: string}
>;

export async function loadFormTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<FormTemplate>> {
  return requestApi({
    send: async (api, options) =>
      api.getTemplate({...options, path: {template_id: id}}),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read: readFormTemplate,
  });
}

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  signal: AbortSignal,
): Promise<ApiResult<Blob>> {
  const {operation, mediaType} = documentRequests[format];
  return requestApi({
    send: async (api, options) =>
      api[operation]({
        ...options,
        // The answer is a file, not JSON.
        parseAs: 'blob',
        body: {answers},
        path: {template_id: id},
      }),
    expectedStatuses: [200],
    timeLimitMs: 60_000,
    signal,
    read: (file, response) =>
      response.headers.get('content-type') === mediaType && file.size > 0
        ? file
        : undefined,
  });
}
