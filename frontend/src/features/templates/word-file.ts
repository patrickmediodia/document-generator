import type {paths} from '@/api-types';

export type WordContentType =
  keyof paths['/api/templates']['post']['requestBody']['content'];

const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml';

/** The content type to upload a file with, judged by its name alone. */
export function wordContentType(fileName: string): WordContentType | undefined {
  const name = fileName.toLowerCase();
  if (name.endsWith('.docx')) {
    return `${wordType}.document`;
  }
  return name.endsWith('.dotx') ? `${wordType}.template` : undefined;
}
