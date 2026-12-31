/* The requests the form makes. */
import type {DocumentFormat} from '@/api/types.gen';
import {documentFile} from '@/lib/document-file';

import type {Answers} from './answers';

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  signal: AbortSignal,
): Promise<Blob> {
  return documentFile({id, format, answers}, signal);
}
