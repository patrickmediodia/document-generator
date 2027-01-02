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
  GetPreviewData,
  GetPreviewErrors,
  GetPreviewResponses,
  GetSessionApiSessionGetData,
  GetSessionApiSessionGetErrors,
  GetSessionApiSessionGetResponses,
  GetTemplateData,
  GetTemplateErrors,
  GetTemplateResponses,
  GetThumbnailData,
  GetThumbnailErrors,
  GetThumbnailResponses,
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
  vDeleteForGoodResponse,
  vDeleteTemplateResponse,
  vGetAttachmentResponse,
  vGetPreviewResponse,
  vGetSessionApiSessionGetResponse,
  vGetTemplateResponse,
  vGetThumbnailResponse,
  vHealthResponse2,
  vListRecycleBinResponse,
  vListTemplatesResponse,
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
 * Get Preview
 *
 * Returns the stored PDF of the template as uploaded, without content
 * coding. It can show values that the upload holds, and never submitted
 * answers. It has at most 25 MiB.
 * Supply no answers, query or body. This read never starts conversion.
 * With sign-in off, only the app on this computer may read. Check the local
 * Host and browser source first.
 * With sign-in on, every signed-in member may read this file of any active
 * template. Require the configured public host, a live session and the
 * matching X-Document-Account header. Origin, when present, must be the
 * public origin, and Sec-Fetch-Site, when present, must be same-origin.
 * In both modes, check access before looking up the template or its file.
 * This includes display checks and range requests.
 * Before each release, verify access, the active template version
 * and its current rendering recipe. A release is a response start, a display
 * check or a further piece of the body. With sign-in on, access means the
 * same live session and account that began the request. Sign-out,
 * back-channel logout or expiry stops a running transfer before its next
 * piece and frees its transfer slot. Stop sending
 * if these checks fail. All responses carry Cache-Control: no-store,
 * X-Content-Type-Options: nosniff and Cross-Origin-Resource-Policy: same-origin.
 * Omit Content-Disposition.
 *
 * Pin one immutable file per response. Set a strong opaque ETag that changes
 * with the bytes, active version, recipe or access context. With sign-in on,
 * the session is part of that context, so a tag works only in the session
 * that received it. X-Preview-Check with a tag from another session,
 * also a new one of the same account, gets 409 preview_unavailable.
 * Never expose a session credential or source fingerprint.
 * Before display, send X-Preview-Check on this same GET with the original
 * ETag and access headers. Accept only 204. Otherwise cancel and clear the
 * attempt. Never display a late response after locking or leaving.
 *
 * Pin the first response's ETag and total length for this reader attempt.
 * Use If-Range on later slices. Check the tag, length and requested interval
 * before joining bytes. A full response replaces all fragments. On a changed
 * or missing tag, inconsistent length or wrong interval, cancel and clear
 * the attempt. Require a fresh open.
 */
export const getPreview = <ThrowOnError extends boolean = false>(
  options: Options<GetPreviewData, ThrowOnError>,
): RequestResult<GetPreviewResponses, GetPreviewErrors, ThrowOnError> =>
  (options.client ?? client).get<
    GetPreviewResponses,
    GetPreviewErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vGetPreviewResponse, data),
    url: '/api/templates/{template_id}/preview',
    ...options,
  });

/**
 * Get Thumbnail
 *
 * Returns a stored PNG of page one of the same Word copy used for the PDF.
 * It can show values that the upload holds, and never submitted answers.
 * Send the full PNG without content coding. Ignore Range and If-Range on
 * file reads.
 * Supply no answers, query or body. This read never starts conversion.
 * With sign-in off, only the app on this computer may read. Check the local
 * Host and browser source first.
 * With sign-in on, every signed-in member may read this file of any active
 * template. Require the configured public host, a live session and the
 * matching X-Document-Account header. Origin, when present, must be the
 * public origin, and Sec-Fetch-Site, when present, must be same-origin.
 * In both modes, check access before looking up the template or its file.
 * This includes display checks and range requests.
 * Before each release, verify access, the active template version
 * and its current rendering recipe. A release is a response start, a display
 * check or a further piece of the body. With sign-in on, access means the
 * same live session and account that began the request. Sign-out,
 * back-channel logout or expiry stops a running transfer before its next
 * piece and frees its transfer slot. Stop sending
 * if these checks fail. All responses carry Cache-Control: no-store,
 * X-Content-Type-Options: nosniff and Cross-Origin-Resource-Policy: same-origin.
 * Omit Content-Disposition.
 *
 * Pin one immutable file per response. Set a strong opaque ETag that changes
 * with the bytes, active version, recipe or access context. With sign-in on,
 * the session is part of that context, so a tag works only in the session
 * that received it. X-Preview-Check with a tag from another session,
 * also a new one of the same account, gets 409 preview_unavailable.
 * Never expose a session credential or source fingerprint.
 * Before display, send X-Preview-Check on this same GET with the original
 * ETag and access headers. Accept only 204. Otherwise cancel and clear the
 * attempt. Never display a late response after locking or leaving.
 */
export const getThumbnail = <ThrowOnError extends boolean = false>(
  options: Options<GetThumbnailData, ThrowOnError>,
): RequestResult<GetThumbnailResponses, GetThumbnailErrors, ThrowOnError> =>
  (options.client ?? client).get<
    GetThumbnailResponses,
    GetThumbnailErrors,
    ThrowOnError
  >({
    responseValidator: async (data) =>
      await v.parseAsync(vGetThumbnailResponse, data),
    url: '/api/templates/{template_id}/thumbnail',
    ...options,
  });

/**
 * Create Document
 *
 * Fills the template once. The required format selects Word (word)
 * or PDF (pdf). Only PDF uses a converter. Stores nothing.
 * Ignore Accept even if it excludes the requested type. Never
 * substitute another format or a prepared preview.
 * Local requests need no sign-in. On a configured installation require
 * the live session and matching account header before reading answers.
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
 * Get Attachment
 *
 * Navigate a same-origin iframe on the configured public host with exactly one valid __Host-session cookie. No X-Document-Account header is needed. Immediately before sending bytes the server atomically checks that the original POST session is still live for the original account and claims the file once. The ID, an account tag or a different session for the same account cannot authorize release. A foreign request leaves the original operation and session untouched. Never log the ID or file URL. Once claimed, sign-out, back-channel logout and expiry do not stop the transfer. The app sends one file for at most 5 minutes. Data already handed to the connection may still arrive after that. No redirects, range resumes, HEAD claims or retries. Errors carry no file or Content-Disposition header.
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
 * For a browser to open, not to fetch. Leads to the provider, and in the end to the page at `/`. If signing in fails, the page's address has `sign_in` with `failed`, `not_allowed` or `unavailable`. Without sign-in, it leads to the page at once. With the sign-in chooser, which `sign_in_chooser` of `/api/session` reports, a request without `method` leads to the page at `/sign-in`, and one with `method` leads to the provider. An unknown or repeated `method` starts no sign-in and fails with `failed`. Without the chooser, `method` has no effect.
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
