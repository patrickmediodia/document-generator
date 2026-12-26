/* The requests the gallery makes. */
import type {paths} from '@/api-types';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';
import {requestRestore} from '@/lib/restore-template';
import {templatesPath, templateUrl} from '@/lib/template-url';

import {
  readTemplate,
  readTemplateList,
  readUploadedTemplate,
} from './template-answers';
import type {
  TemplateDetails,
  TemplateSummary,
  UploadedTemplate,
} from './template-answers';

export type WordContentType =
  keyof paths['/api/templates']['post']['requestBody']['content'];

/** A file that passed the checks, with the type to send it as. */
export interface Upload {
  file: File;
  contentType: WordContentType;
}

export async function listTemplates(
  signal: AbortSignal,
): Promise<ApiResult<TemplateSummary[]>> {
  return requestApi({
    url: templatesPath,
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: readTemplateList,
  });
}

export async function getTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<TemplateDetails>> {
  return requestApi({
    url: templateUrl(id),
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: readTemplate,
  });
}

export async function uploadTemplate(
  {file, contentType}: Upload,
  signal: AbortSignal,
): Promise<ApiResult<UploadedTemplate>> {
  const query = new URLSearchParams({filename: file.name});
  return requestApi({
    url: `${templatesPath}?${query.toString()}`,
    method: 'POST',
    body: file,
    contentType,
    // 200: the file was stored already.
    expectedStatuses: [201, 200],
    timeLimitMs: 60_000,
    signal,
    readData: readUploadedTemplate,
  });
}

export async function deleteTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<null>> {
  return requestApi({
    url: templateUrl(id),
    method: 'DELETE',
    expectedStatuses: [204],
    timeLimitMs: 10_000,
    signal,
    // The status is the whole answer.
    readData: () => Promise.resolve(null),
  });
}

/** Gives the template as it is in the gallery again. */
export async function restoreTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<TemplateDetails>> {
  return requestRestore(id, signal, readTemplate);
}
