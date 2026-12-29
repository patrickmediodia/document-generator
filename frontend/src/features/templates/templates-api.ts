/* The changes that the gallery asks the API for. */
import * as api from '@/api/sdk.gen';
import type {Template} from '@/api/types.gen';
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

/*
 * The client's check passes an answer that is either kind of template, so one
 * that was stored already is checked as a stored one.
 */
async function readUpload(
  answer: Template,
  {status}: Response,
): Promise<UploadedTemplate> {
  if (status === 201) {
    return readUploadedTemplate(answer, false);
  }
  // 200: the file was stored already.
  const stored = await vStoredTemplate['~standard'].validate(answer);
  if (status !== 200 || stored.issues) {
    throw new ApiFailure({kind: 'unanswered'});
  }
  return readUploadedTemplate(answer, true);
}

export async function uploadTemplate(
  {file, contentType}: Upload,
  signal: AbortSignal,
): Promise<UploadedTemplate> {
  const {data, response} = await api.uploadTemplate({
    body: file,
    headers: {'Content-Type': contentType},
    query: {filename: file.name},
    fetch: fetchWithin(60_000),
    signal,
    throwOnError: true,
  });
  const uploaded = await readUpload(data, response);
  dropIfLeft(signal);
  return uploaded;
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
