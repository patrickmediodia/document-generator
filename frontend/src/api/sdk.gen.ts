// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import * as v from 'valibot';

import type {
  Client,
  ClientMeta,
  Options as Options2,
  RequestResult,
  TDataShape,
} from './client';
import {client} from './client.gen';
import type {
  CreateDocumentData,
  CreateDocumentErrors,
  CreateDocumentResponses,
  CreatePdfData,
  CreatePdfErrors,
  CreatePdfResponses,
  DeleteForGoodData,
  DeleteForGoodErrors,
  DeleteForGoodResponses,
  DeleteTemplateData,
  DeleteTemplateErrors,
  DeleteTemplateResponses,
  GetTemplateData,
  GetTemplateErrors,
  GetTemplateResponses,
  HealthData,
  HealthResponses,
  ListRecycleBinData,
  ListRecycleBinErrors,
  ListRecycleBinResponses,
  ListTemplatesData,
  ListTemplatesErrors,
  ListTemplatesResponses,
  RestoreTemplateData,
  RestoreTemplateErrors,
  RestoreTemplateResponses,
  UploadTemplateData,
  UploadTemplateErrors,
  UploadTemplateResponses,
} from './types.gen';
import {
  vCreateDocumentResponse,
  vCreatePdfResponse,
  vDeleteForGoodResponse,
  vDeleteTemplateResponse,
  vGetTemplateResponse,
  vHealthResponse2,
  vListRecycleBinResponse,
  vListTemplatesResponse,
  vRestoreTemplateResponse,
  vUploadTemplateResponse,
} from './valibot.gen';

export type Options<
  TData extends TDataShape = TDataShape,
  ThrowOnError extends boolean = boolean,
  TResponse = unknown,
> = Options2<TData, ThrowOnError, TResponse> & {
  /**
   * You can provide a client instance returned by `createClient()` instead of
   * individual options. This might be also useful if you want to implement a
   * custom client.
   */
  client?: Client;
  /**
   * You can pass arbitrary values through the `meta` object. This can be
   * used to access values that aren't defined as part of the SDK function.
   */
  meta?: keyof ClientMeta extends never ? Record<string, unknown> : ClientMeta;
};

/**
 * Health
 *
 * Returns the API health status.
 */
export const health = <ThrowOnError extends boolean = false>(
  options?: Options<HealthData, ThrowOnError>,
): RequestResult<HealthResponses, unknown, ThrowOnError> =>
  (options?.client ?? client).get<HealthResponses, unknown, ThrowOnError>({
    responseValidator: async (data) =>
      await v.parseAsync(vHealthResponse2, data),
    url: '/api/health',
    ...options,
  });

/**
 * List Templates
 *
 * Returns every template that can be read, newest first.
 */
export const listTemplates = <ThrowOnError extends boolean = false>(
  options?: Options<ListTemplatesData, ThrowOnError>,
): RequestResult<ListTemplatesResponses, ListTemplatesErrors, ThrowOnError> =>
  (options?.client ?? client).get<
    ListTemplatesResponses,
    ListTemplatesErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vListTemplatesResponse, data),
    url: '/api/templates',
    ...options,
  });

/**
 * Upload Template
 *
 * Checks, scans and stores a Word document.
 */
export const uploadTemplate = <ThrowOnError extends boolean = false>(
  options: Options<UploadTemplateData, ThrowOnError>,
): RequestResult<UploadTemplateResponses, UploadTemplateErrors, ThrowOnError> =>
  (options.client ?? client).post<
    UploadTemplateResponses,
    UploadTemplateErrors,
    ThrowOnError
  >({
    bodySerializer: null,
    responseValidator: async (data) =>
      await v.parseAsync(vUploadTemplateResponse, data),
    url: '/api/templates',
    ...options,
    headers: {
      'Content-Type':
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      ...options.headers,
    },
  });

/**
 * Delete Template
 *
 * Moves one template to the recycle bin, which removes it after 30 days. A template that is there already stays as it is.
 */
export const deleteTemplate = <ThrowOnError extends boolean = false>(
  options: Options<DeleteTemplateData, ThrowOnError>,
): RequestResult<DeleteTemplateResponses, DeleteTemplateErrors, ThrowOnError> =>
  (options.client ?? client).delete<
    DeleteTemplateResponses,
    DeleteTemplateErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vDeleteTemplateResponse, data),
    url: '/api/templates/{template_id}',
    ...options,
  });

/**
 * Get Template
 *
 * Returns one template with its fields.
 */
export const getTemplate = <ThrowOnError extends boolean = false>(
  options: Options<GetTemplateData, ThrowOnError>,
): RequestResult<GetTemplateResponses, GetTemplateErrors, ThrowOnError> =>
  (options.client ?? client).get<
    GetTemplateResponses,
    GetTemplateErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vGetTemplateResponse, data),
    url: '/api/templates/{template_id}',
    ...options,
  });

/**
 * Create Document
 *
 * Fills a template and returns the Word document. Stores nothing.
 */
export const createDocument = <ThrowOnError extends boolean = false>(
  options: Options<CreateDocumentData, ThrowOnError>,
): RequestResult<CreateDocumentResponses, CreateDocumentErrors, ThrowOnError> =>
  (options.client ?? client).post<
    CreateDocumentResponses,
    CreateDocumentErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vCreateDocumentResponse, data),
    url: '/api/templates/{template_id}/documents',
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

/**
 * Create Pdf
 *
 * Fills a template and returns it as a PDF. Stores nothing.
 */
export const createPdf = <ThrowOnError extends boolean = false>(
  options: Options<CreatePdfData, ThrowOnError>,
): RequestResult<CreatePdfResponses, CreatePdfErrors, ThrowOnError> =>
  (options.client ?? client).post<
    CreatePdfResponses,
    CreatePdfErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vCreatePdfResponse, data),
    url: '/api/templates/{template_id}/pdfs',
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

/**
 * List Recycle Bin
 *
 * Returns every readable deleted template, the last deleted first.
 */
export const listRecycleBin = <ThrowOnError extends boolean = false>(
  options?: Options<ListRecycleBinData, ThrowOnError>,
): RequestResult<ListRecycleBinResponses, ListRecycleBinErrors, ThrowOnError> =>
  (options?.client ?? client).get<
    ListRecycleBinResponses,
    ListRecycleBinErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vListRecycleBinResponse, data),
    url: '/api/recycle-bin',
    ...options,
  });

/**
 * Delete For Good
 *
 * Removes one template in the recycle bin, and its file, for good.
 */
export const deleteForGood = <ThrowOnError extends boolean = false>(
  options: Options<DeleteForGoodData, ThrowOnError>,
): RequestResult<DeleteForGoodResponses, DeleteForGoodErrors, ThrowOnError> =>
  (options.client ?? client).delete<
    DeleteForGoodResponses,
    DeleteForGoodErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vDeleteForGoodResponse, data),
    url: '/api/recycle-bin/{template_id}',
    ...options,
  });

/**
 * Restore Template
 *
 * Brings a template in the recycle bin back to the gallery, with a number behind its name if another one has it by now. A template that is in the gallery stays as it is.
 */
export const restoreTemplate = <ThrowOnError extends boolean = false>(
  options: Options<RestoreTemplateData, ThrowOnError>,
): RequestResult<
  RestoreTemplateResponses,
  RestoreTemplateErrors,
  ThrowOnError
> =>
  (options.client ?? client).post<
    RestoreTemplateResponses,
    RestoreTemplateErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vRestoreTemplateResponse, data),
    url: '/api/recycle-bin/{template_id}/restore',
    ...options,
  });
