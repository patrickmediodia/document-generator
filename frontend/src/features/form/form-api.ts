/* The requests the form makes. */
import * as api from '@/api/sdk.gen';
import type {DownloadWork} from '@/lib/work-account';
import {fetchWithin} from '@/lib/api-config';
import {ApiFailure, dropIfLeft} from '@/lib/api-failure';

import {requestAttachment} from './attachment';
import type {Answers} from './answers';

/** The kinds of file that a form can be downloaded as. */
export type DocumentFormat = 'word' | 'pdf';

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
  {signal, verify}: DownloadWork,
): Promise<Blob | undefined> {
  const {operation, mediaType} = documentRequests[format];
  dropIfLeft(signal);
  const prepare = 60_000;
  if (verify) {
    await requestAttachment(
      async (limited) => {
        const {response} = await api[operation]({
          parseAs: 'stream',
          body: {answers},
          path: {template_id: id},
          fetch: fetchWithin(prepare, [200], 'stream'),
          signal: limited,
          throwOnError: true,
        });
        return response;
      },
      {signal, verify},
      prepare,
    );
    return undefined;
  }
  const {data, response} = await api[operation]({
    parseAs: 'blob',
    body: {answers},
    path: {template_id: id},
    fetch: fetchWithin(prepare),
    signal,
    throwOnError: true,
  });
  dropIfLeft(signal);
  if (response.headers.get('content-type') !== mediaType) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return data;
}
