/* The requests the form makes. */
import type {components} from '@/api-types';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';
import {templateUrl} from '@/lib/template-url';

import type {Answers} from './answers';
import {readFormTemplate} from './form-template';
import type {FormTemplate} from './form-template';

/** The kinds of file that a form can be downloaded as. */
export type DocumentFormat = 'word' | 'pdf';

/** Where each kind is asked for, and what comes back. */
const documentRequests = {
  word: {
    path: 'documents',
    mediaType:
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  },
  pdf: {path: 'pdfs', mediaType: 'application/pdf'},
} as const satisfies Record<DocumentFormat, {path: string; mediaType: string}>;

export async function loadFormTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<FormTemplate>> {
  return requestApi({
    url: templateUrl(id),
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: readFormTemplate,
  });
}

async function readDocument(
  response: Response,
  mediaType: string,
): Promise<Blob | undefined> {
  if (response.headers.get('content-type') !== mediaType) {
    return undefined;
  }
  const bytes = await response.blob();
  return bytes.size > 0 ? bytes : undefined;
}

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  signal: AbortSignal,
): Promise<ApiResult<Blob>> {
  const body: components['schemas']['DocumentRequest'] = {answers};
  const {path, mediaType} = documentRequests[format];
  return requestApi({
    url: `${templateUrl(id)}/${path}`,
    method: 'POST',
    body: JSON.stringify(body),
    contentType: 'application/json',
    expectedStatuses: [200],
    timeLimitMs: 60_000,
    signal,
    readData: async (response) => readDocument(response, mediaType),
  });
}
