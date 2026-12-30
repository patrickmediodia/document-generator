/* Requests a Word or PDF file, checking the response before use. */
import type {DocumentRequest} from '@/api/types.gen';
import type * as api from '@/api/sdk.gen';
import {fetchWithin} from '@/lib/api-config';
import {ApiFailure, dropIfLeft} from '@/lib/api-failure';

const mediaTypes = {
  word: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  pdf: 'application/pdf',
} as const;

/** Asks for the document of one kind that the answers fill. */
export async function documentFile(
  operation: typeof api.createDocument | typeof api.createPdf,
  {
    id,
    format,
    answers,
  }: {
    id: string;
    format: keyof typeof mediaTypes;
    answers: DocumentRequest['answers'];
  },
  signal: AbortSignal,
): Promise<Blob> {
  const {data, response} = await operation({
    parseAs: 'blob',
    body: {answers},
    path: {template_id: id},
    fetch: fetchWithin(60_000),
    signal,
    throwOnError: true,
  });
  dropIfLeft(signal);
  if (response.headers.get('content-type') !== mediaTypes[format]) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return data;
}
