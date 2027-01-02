/* The requests the form makes. */
import * as api from '@/api/sdk.gen';
import type {DocumentFormat} from '@/api/types.gen';
import {fetchWithin} from '@/lib/api-config';
import {dropIfLeft} from '@/lib/api-failure';
import {documentFile} from '@/lib/document-file';
import type {DownloadWork} from '@/lib/work-account';

import {requestAttachment} from './attachment';
import type {Answers} from './answers';

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  {signal, verify}: DownloadWork,
): Promise<Blob | undefined> {
  dropIfLeft(signal);
  if (!verify) {
    return documentFile({id, format, answers}, signal);
  }
  const prepare = 60_000;
  await requestAttachment(
    async (limited) => {
      const {response} = await api.createDocument({
        parseAs: 'stream',
        body: {format, answers},
        path: {template_id: id},
        fetch: fetchWithin(prepare, {stream: true}),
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
