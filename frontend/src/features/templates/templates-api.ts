/* The three requests the gallery makes. */
import type {paths} from '@/api-types';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';

import {readTemplateList, readUploadedTemplate} from './template-answers';
import type {TemplateSummary, UploadedTemplate} from './template-answers';

const templatesPath = '/api/templates' satisfies keyof paths;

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
    expectedStatus: 200,
    timeLimitMs: 10_000,
    signal,
    readData: readTemplateList,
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
    expectedStatus: 201,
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
    url: `${templatesPath}/${encodeURIComponent(id)}`,
    method: 'DELETE',
    expectedStatus: 204,
    timeLimitMs: 10_000,
    signal,
    // The status is the whole answer.
    readData: () => Promise.resolve(null),
  });
}
