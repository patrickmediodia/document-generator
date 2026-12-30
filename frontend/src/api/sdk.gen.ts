// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import * as v from 'valibot';

import {
  type Client,
  type ClientMeta,
  type Options as Options2,
  type RequestResult,
  type TDataShape,
  urlSearchParamsBodySerializer,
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
  EndSessionsApiSessionBackchannelLogoutPostData,
  EndSessionsApiSessionBackchannelLogoutPostErrors,
  EndSessionsApiSessionBackchannelLogoutPostResponses,
  FinishSignInApiSessionCallbackGetData,
  FinishSignInApiSessionCallbackGetErrors,
  GetAttachmentData,
  GetAttachmentErrors,
  GetAttachmentResponses,
  GetSessionApiSessionGetData,
  GetSessionApiSessionGetErrors,
  GetSessionApiSessionGetResponses,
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
  PreviewTemplateData,
  PreviewTemplateErrors,
  PreviewTemplateResponses,
  RestoreTemplateData,
  RestoreTemplateErrors,
  RestoreTemplateResponses,
  SignOutApiSessionLogoutPostData,
  SignOutApiSessionLogoutPostErrors,
  SignOutApiSessionLogoutPostResponses,
  StartSignInApiSessionLoginGetData,
  StartSignInApiSessionLoginGetErrors,
  UploadTemplateData,
  UploadTemplateErrors,
  UploadTemplateResponses,
} from './types.gen';
import {
  vCreateDocumentResponse,
  vCreatePdfResponse,
  vDeleteForGoodResponse,
  vDeleteTemplateResponse,
  vGetAttachmentResponse,
  vGetSessionApiSessionGetResponse,
  vGetTemplateResponse,
  vHealthResponse2,
  vListRecycleBinResponse,
  vListTemplatesResponse,
  vPreviewTemplateResponse,
  vRestoreTemplateResponse,
  vSignOutApiSessionLogoutPostResponse,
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
 * Fills a Word template without persisting the answers or document.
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
 * Fills a template and converts it to PDF without persisting the answers or file.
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
 * Preview Template
 *
 * Renders a blank PDF without field defaults, storage or an attachment.
 */
export const previewTemplate = <ThrowOnError extends boolean = false>(
  options: Options<PreviewTemplateData, ThrowOnError>,
): RequestResult<
  PreviewTemplateResponses,
  PreviewTemplateErrors,
  ThrowOnError
> =>
  (options.client ?? client).post<
    PreviewTemplateResponses,
    PreviewTemplateErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vPreviewTemplateResponse, data),
    url: '/api/templates/{template_id}/preview',
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

/**
 * Get Attachment
 *
 * Navigate a same-origin iframe on the configured public host with exactly one valid __Host-session cookie. No X-Document-Account header is needed. Immediately before sending bytes the server atomically checks that the original POST session is still live for the original account and claims the file once. The ID, an account tag or a different session for the same account cannot authorize release. A foreign request leaves the original operation and session untouched. Never log the ID or file URL. No redirects, range resumes, HEAD claims or retries. Errors carry no file or Content-Disposition header.
 */
export const getAttachment = <ThrowOnError extends boolean = false>(
  options: Options<GetAttachmentData, ThrowOnError>,
): RequestResult<GetAttachmentResponses, GetAttachmentErrors, ThrowOnError> =>
  (options.client ?? client).get<
    GetAttachmentResponses,
    GetAttachmentErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vGetAttachmentResponse, data),
    url: '/api/downloads/{request_id}',
    ...options,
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

/**
 * Get Session
 *
 * Says whether sign-in is on, and who is signed in. It needs no sign-in.
 */
export const getSessionApiSessionGet = <ThrowOnError extends boolean = false>(
  options?: Options<GetSessionApiSessionGetData, ThrowOnError>,
): RequestResult<
  GetSessionApiSessionGetResponses,
  GetSessionApiSessionGetErrors,
  ThrowOnError
> =>
  (options?.client ?? client).get<
    GetSessionApiSessionGetResponses,
    GetSessionApiSessionGetErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vGetSessionApiSessionGetResponse, data),
    url: '/api/session',
    ...options,
  });

/**
 * Start Sign In
 *
 * For a browser to open, not to fetch. Leads to the provider, and in the end to the page at `/`. If signing in fails, the page's address has `sign_in` with `failed`, `not_allowed` or `unavailable`. Without sign-in, it leads to the page at once.
 */
export const startSignInApiSessionLoginGet = <
  ThrowOnError extends boolean = false,
>(
  options?: Options<StartSignInApiSessionLoginGetData, ThrowOnError>,
): RequestResult<unknown, StartSignInApiSessionLoginGetErrors, ThrowOnError> =>
  (options?.client ?? client).get<
    unknown,
    StartSignInApiSessionLoginGetErrors,
    ThrowOnError
  >({url: '/api/session/login', ...options});

/**
 * Finish Sign In
 *
 * Where the provider sends the browser back to. Only the provider uses it.
 */
export const finishSignInApiSessionCallbackGet = <
  ThrowOnError extends boolean = false,
>(
  options?: Options<FinishSignInApiSessionCallbackGetData, ThrowOnError>,
): RequestResult<
  unknown,
  FinishSignInApiSessionCallbackGetErrors,
  ThrowOnError
> =>
  (options?.client ?? client).get<
    unknown,
    FinishSignInApiSessionCallbackGetErrors,
    ThrowOnError
  >({url: '/api/session/callback', ...options});

/**
 * Sign Out
 *
 * Ends this browser's session in the app, if there is one. The session at the provider stays.
 */
export const signOutApiSessionLogoutPost = <
  ThrowOnError extends boolean = false,
>(
  options?: Options<SignOutApiSessionLogoutPostData, ThrowOnError>,
): RequestResult<
  SignOutApiSessionLogoutPostResponses,
  SignOutApiSessionLogoutPostErrors,
  ThrowOnError
> =>
  (options?.client ?? client).post<
    SignOutApiSessionLogoutPostResponses,
    SignOutApiSessionLogoutPostErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vSignOutApiSessionLogoutPostResponse, data),
    url: '/api/session/logout',
    ...options,
  });

/**
 * End Sessions
 *
 * Ends the sessions that a signed logout token names. Only the provider uses it, as OpenID Connect Back-Channel Logout 1.0 says.
 */
export const endSessionsApiSessionBackchannelLogoutPost = <
  ThrowOnError extends boolean = false,
>(
  options: Options<
    EndSessionsApiSessionBackchannelLogoutPostData,
    ThrowOnError
  >,
): RequestResult<
  EndSessionsApiSessionBackchannelLogoutPostResponses,
  EndSessionsApiSessionBackchannelLogoutPostErrors,
  ThrowOnError
> =>
  (options.client ?? client).post<
    EndSessionsApiSessionBackchannelLogoutPostResponses,
    EndSessionsApiSessionBackchannelLogoutPostErrors,
    ThrowOnError
  >({
    ...urlSearchParamsBodySerializer,
    url: '/api/session/backchannel-logout',
    ...options,
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      ...options.headers,
    },
  });
