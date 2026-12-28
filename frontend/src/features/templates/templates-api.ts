/* The requests the gallery makes. */
import type {Template} from '@/api/types.gen';
import {vStoredTemplate} from '@/api/valibot.gen';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';
import {requestRestore} from '@/lib/restore-template';

import {readTemplate, readUploadedTemplate} from './template-answers';
import type {
  TemplateDetails,
  TemplateSummary,
  UploadedTemplate,
} from './template-answers';

export type WordContentType =
  | 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  | 'application/vnd.openxmlformats-officedocument.wordprocessingml.template';

/** A file that passed the checks, with the type to send it as. */
export interface Upload {
  file: File;
  contentType: WordContentType;
}

export async function listTemplates(
  signal: AbortSignal,
): Promise<ApiResult<TemplateSummary[]>> {
  return requestApi({
    send: async (api, options) => api.listTemplates(options),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read: ({templates}) => templates,
  });
}

export async function getTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<TemplateDetails>> {
  return requestApi({
    send: async (api, options) =>
      api.getTemplate({...options, path: {template_id: id}}),
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    read: readTemplate,
  });
}

/*
 * The client's check passes an answer that is either kind of template, so one
 * that was stored already is checked as a stored one.
 */
async function readUpload(
  answer: Template,
  {status}: Response,
): Promise<UploadedTemplate | undefined> {
  if (status !== 200) {
    return readUploadedTemplate(answer, false);
  }
  const stored = await vStoredTemplate['~standard'].validate(answer);
  return stored.issues ? undefined : readUploadedTemplate(answer, true);
}

export async function uploadTemplate(
  {file, contentType}: Upload,
  signal: AbortSignal,
): Promise<ApiResult<UploadedTemplate>> {
  return requestApi({
    send: async (api, options) =>
      api.uploadTemplate({
        ...options,
        body: file,
        headers: {'Content-Type': contentType},
        query: {filename: file.name},
      }),
    // 200: the file was stored already.
    expectedStatuses: [201, 200],
    timeLimitMs: 60_000,
    signal,
    read: readUpload,
  });
}

export async function deleteTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<null>> {
  return requestApi({
    send: async (api, options) =>
      api.deleteTemplate({...options, path: {template_id: id}}),
    expectedStatuses: [204],
    timeLimitMs: 10_000,
    signal,
    // The status is the whole answer.
    read: () => null,
  });
}

/** Gives the template as it is in the gallery again. */
export async function restoreTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<TemplateDetails>> {
  return requestRestore(id, signal, readTemplate);
}
