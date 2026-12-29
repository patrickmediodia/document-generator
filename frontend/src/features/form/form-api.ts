/* The requests the form makes. */
import * as api from '@/api/sdk.gen';
import {fetchWithin} from '@/lib/api-config';
import {ApiFailure, dropIfLeft} from '@/lib/api-failure';

import type {Answers} from './answers';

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

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  signal: AbortSignal,
): Promise<Blob> {
  const {operation, mediaType} = documentRequests[format];
  const {data, response} = await api[operation]({
    // The answer is a file, not JSON.
    parseAs: 'blob',
    body: {answers},
    path: {template_id: id},
    fetch: fetchWithin(60_000),
    signal,
    throwOnError: true,
  });
  dropIfLeft(signal);
  if (response.headers.get('content-type') !== mediaType) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return data;
}
