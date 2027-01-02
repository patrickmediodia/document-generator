/* The changes that the gallery asks the API for. */
import * as api from '@/api/sdk.gen';
import {vStoredTemplate} from '@/api/valibot.gen';
import {fetchWithin} from '@/lib/api-config';
import {ApiFailure, dropIfLeft} from '@/lib/api-failure';

import {readTemplate, readUploadedTemplate} from './template-answers';
import type {TemplateDetails, UploadedTemplate} from './template-answers';

export type WordContentType =
  | 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  | 'application/vnd.openxmlformats-officedocument.wordprocessingml.template';

/** A file that passed the checks, with the type to send it as. */
export interface Upload {
  file: File;
  contentType: WordContentType;
}

export async function uploadTemplate(
  {file, contentType}: Upload,
  signal: AbortSignal,
): Promise<UploadedTemplate> {
  const {data, response} = await api.uploadTemplate({
    body: file,
    headers: {'Content-Type': contentType},
    query: {filename: file.name},
    fetch: fetchWithin(60_000, {statuses: [200, 201]}),
    signal,
    throwOnError: true,
  });
  // The client's union accepts a plain template even with invalid stored fields.
  const stored = await vStoredTemplate['~standard'].validate(data);
  if (stored.issues) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  dropIfLeft(signal);
  return readUploadedTemplate(data, response.status === 200);
}

export async function deleteTemplate(id: string): Promise<void> {
  await api.deleteTemplate({path: {template_id: id}, throwOnError: true});
}

/** Gives the template as it is in the gallery again. */
export async function restoreTemplate(id: string): Promise<TemplateDetails> {
  const {data} = await api.restoreTemplate({
    path: {template_id: id},
    throwOnError: true,
  });
  return readTemplate(data);
}
