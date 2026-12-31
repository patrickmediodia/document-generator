/* The requests the form makes. */
import * as api from '@/api/sdk.gen';
import {documentFile} from '@/lib/document-file';

import type {Answers} from './answers';

/** The kinds of file that a form can be downloaded as. */
export type DocumentFormat = 'word' | 'pdf';

/** Asks for the document of one kind that the answers fill. */
export async function createDocument(
  {id, format}: {id: string; format: DocumentFormat},
  answers: Answers,
  signal: AbortSignal,
): Promise<Blob> {
  const operation = format === 'pdf' ? api.createPdf : api.createDocument;
  return documentFile(operation, {id, format, answers}, signal);
}
