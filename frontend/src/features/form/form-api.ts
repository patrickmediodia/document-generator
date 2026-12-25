/* The requests the form makes. */
import type {components} from '@/api-types';
import {requestApi} from '@/lib/request-api';
import type {ApiResult} from '@/lib/request-api';
import {templateUrl} from '@/lib/template-url';

import type {Answers} from './answers';
import {readFormTemplate} from './form-template';
import type {FormTemplate} from './form-template';

const wordType =
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

export async function loadFormTemplate(
  id: string,
  signal: AbortSignal,
): Promise<ApiResult<FormTemplate>> {
  return requestApi({
    url: templateUrl(id),
    method: 'GET',
    expectedStatuses: [200],
    timeLimitMs: 10_000,
    signal,
    readData: readFormTemplate,
  });
}

async function readDocument(response: Response): Promise<Blob | undefined> {
  if (response.headers.get('content-type') !== wordType) {
    return undefined;
  }
  const bytes = await response.blob();
  return bytes.size > 0 ? bytes : undefined;
}

/** Asks for the Word document that the answers fill. */
export async function createDocument(
  id: string,
  answers: Answers,
  signal: AbortSignal,
): Promise<ApiResult<Blob>> {
  const body: components['schemas']['DocumentRequest'] = {answers};
  return requestApi({
    url: `${templateUrl(id)}/documents`,
    method: 'POST',
    body: new Blob([JSON.stringify(body)]),
    contentType: 'application/json',
    expectedStatuses: [200],
    timeLimitMs: 60_000,
    signal,
    readData: readDocument,
  });
}
