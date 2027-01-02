// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import {type DefaultError, queryOptions} from '@tanstack/react-query';

import {client} from '../client.gen';
import {
  finishSignInApiSessionCallbackGet,
  getAttachment,
  getPreview,
  getSessionApiSessionGet,
  getTemplate,
  getThumbnail,
  health,
  listRecycleBin,
  listTemplates,
  type Options,
  startSignInApiSessionLoginGet,
} from '../sdk.gen';
import type {
  FinishSignInApiSessionCallbackGetData,
  FinishSignInApiSessionCallbackGetError,
  GetAttachmentData,
  GetAttachmentError,
  GetAttachmentResponse,
  GetPreviewData,
  GetPreviewError,
  GetPreviewResponse,
  GetSessionApiSessionGetData,
  GetSessionApiSessionGetError,
  GetSessionApiSessionGetResponse,
  GetTemplateData,
  GetTemplateError,
  GetTemplateResponse,
  GetThumbnailData,
  GetThumbnailError,
  GetThumbnailResponse,
  HealthData,
  HealthResponse2,
  ListRecycleBinData,
  ListRecycleBinError,
  ListRecycleBinResponse,
  ListTemplatesData,
  ListTemplatesError,
  ListTemplatesResponse,
  StartSignInApiSessionLoginGetData,
  StartSignInApiSessionLoginGetError,
} from '../types.gen';

export type QueryKey<TOptions extends Options> = [
  Pick<TOptions, 'baseUrl' | 'body' | 'headers' | 'path' | 'query'> & {
    _id: string;
    _infinite?: boolean;
    tags?: ReadonlyArray<string>;
  },
];

const createQueryKey = <TOptions extends Options>(
  id: string,
  options?: TOptions,
  infinite?: boolean,
  tags?: ReadonlyArray<string>,
): [QueryKey<TOptions>[0]] => {
  const params: QueryKey<TOptions>[0] = {
    _id: id,
    baseUrl:
      options?.baseUrl || (options?.client ?? client).getConfig().baseUrl,
  } as QueryKey<TOptions>[0];
  if (infinite) {
    params._infinite = infinite;
  }
  if (tags) {
    params.tags = tags;
  }
  if (options?.body) {
    params.body = options.body;
  }
  if (options?.headers) {
    params.headers = options.headers;
  }
  if (options?.path) {
    params.path = options.path;
  }
  if (options?.query) {
    params.query = options.query;
  }
  return [params];
};

export const healthQueryKey = (options?: Options<HealthData>) =>
  createQueryKey('health', options);

/**
 * Health
 *
 * Returns the API health status.
 */
export const healthOptions = (options?: Options<HealthData>) =>
  queryOptions<
    HealthResponse2,
    DefaultError,
    HealthResponse2,
    ReturnType<typeof healthQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await health({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: healthQueryKey(options),
  });

export const listTemplatesQueryKey = (options?: Options<ListTemplatesData>) =>
  createQueryKey('listTemplates', options);

/**
 * List Templates
 *
 * Returns every template that can be read, newest first.
 */
export const listTemplatesOptions = (options?: Options<ListTemplatesData>) =>
  queryOptions<
    ListTemplatesResponse,
    ListTemplatesError,
    ListTemplatesResponse,
    ReturnType<typeof listTemplatesQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await listTemplates({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: listTemplatesQueryKey(options),
  });

export const getTemplateQueryKey = (options: Options<GetTemplateData>) =>
  createQueryKey('getTemplate', options);

/**
 * Get Template
 *
 * Returns one template with its fields.
 */
export const getTemplateOptions = (options: Options<GetTemplateData>) =>
  queryOptions<
    GetTemplateResponse,
    GetTemplateError,
    GetTemplateResponse,
    ReturnType<typeof getTemplateQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await getTemplate({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: getTemplateQueryKey(options),
  });

export const getPreviewQueryKey = (options: Options<GetPreviewData>) =>
  createQueryKey('getPreview', options);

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
export const getPreviewOptions = (options: Options<GetPreviewData>) =>
  queryOptions<
    GetPreviewResponse,
    GetPreviewError,
    GetPreviewResponse,
    ReturnType<typeof getPreviewQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await getPreview({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: getPreviewQueryKey(options),
  });

export const getThumbnailQueryKey = (options: Options<GetThumbnailData>) =>
  createQueryKey('getThumbnail', options);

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
export const getThumbnailOptions = (options: Options<GetThumbnailData>) =>
  queryOptions<
    GetThumbnailResponse,
    GetThumbnailError,
    GetThumbnailResponse,
    ReturnType<typeof getThumbnailQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await getThumbnail({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: getThumbnailQueryKey(options),
  });

export const getAttachmentQueryKey = (options: Options<GetAttachmentData>) =>
  createQueryKey('getAttachment', options);

/**
 * Get Attachment
 *
 * Navigate a same-origin iframe on the configured public host with exactly one valid __Host-session cookie. No X-Document-Account header is needed. Immediately before sending bytes the server atomically checks that the original POST session is still live for the original account and claims the file once. The ID, an account tag or a different session for the same account cannot authorize release. A foreign request leaves the original operation and session untouched. Never log the ID or file URL. Once claimed, sign-out, back-channel logout and expiry do not stop the transfer. The app sends one file for at most 5 minutes. Data already handed to the connection may still arrive after that. No redirects, range resumes, HEAD claims or retries. Errors carry no file or Content-Disposition header.
 */
export const getAttachmentOptions = (options: Options<GetAttachmentData>) =>
  queryOptions<
    GetAttachmentResponse,
    GetAttachmentError,
    GetAttachmentResponse,
    ReturnType<typeof getAttachmentQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await getAttachment({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: getAttachmentQueryKey(options),
  });

export const listRecycleBinQueryKey = (options?: Options<ListRecycleBinData>) =>
  createQueryKey('listRecycleBin', options);

/**
 * List Recycle Bin
 *
 * Returns every readable deleted template, the last deleted first.
 */
export const listRecycleBinOptions = (options?: Options<ListRecycleBinData>) =>
  queryOptions<
    ListRecycleBinResponse,
    ListRecycleBinError,
    ListRecycleBinResponse,
    ReturnType<typeof listRecycleBinQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await listRecycleBin({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: listRecycleBinQueryKey(options),
  });

export const getSessionApiSessionGetQueryKey = (
  options?: Options<GetSessionApiSessionGetData>,
) => createQueryKey('getSessionApiSessionGet', options);

/**
 * Get Session
 *
 * Says whether sign-in is on, and who is signed in. It needs no sign-in.
 */
export const getSessionApiSessionGetOptions = (
  options?: Options<GetSessionApiSessionGetData>,
) =>
  queryOptions<
    GetSessionApiSessionGetResponse,
    GetSessionApiSessionGetError,
    GetSessionApiSessionGetResponse,
    ReturnType<typeof getSessionApiSessionGetQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await getSessionApiSessionGet({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: getSessionApiSessionGetQueryKey(options),
  });

export const startSignInApiSessionLoginGetQueryKey = (
  options?: Options<StartSignInApiSessionLoginGetData>,
) => createQueryKey('startSignInApiSessionLoginGet', options);

/**
 * Start Sign In
 *
 * For a browser to open, not to fetch. Leads to the provider, and in the end to the page at `/`. If signing in fails, the page's address has `sign_in` with `failed`, `not_allowed` or `unavailable`. Without sign-in, it leads to the page at once. With the sign-in chooser, which `sign_in_chooser` of `/api/session` reports, a request without `method` leads to the page at `/sign-in`, and one with `method` leads to the provider. An unknown or repeated `method` starts no sign-in and fails with `failed`. Without the chooser, `method` has no effect.
 */
export const startSignInApiSessionLoginGetOptions = (
  options?: Options<StartSignInApiSessionLoginGetData>,
) =>
  queryOptions<
    unknown,
    StartSignInApiSessionLoginGetError,
    unknown,
    ReturnType<typeof startSignInApiSessionLoginGetQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await startSignInApiSessionLoginGet({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: startSignInApiSessionLoginGetQueryKey(options),
  });

export const finishSignInApiSessionCallbackGetQueryKey = (
  options?: Options<FinishSignInApiSessionCallbackGetData>,
) => createQueryKey('finishSignInApiSessionCallbackGet', options);

/**
 * Finish Sign In
 *
 * Where the provider sends the browser back to. Only the provider uses it.
 */
export const finishSignInApiSessionCallbackGetOptions = (
  options?: Options<FinishSignInApiSessionCallbackGetData>,
) =>
  queryOptions<
    unknown,
    FinishSignInApiSessionCallbackGetError,
    unknown,
    ReturnType<typeof finishSignInApiSessionCallbackGetQueryKey>
  >({
    queryFn: async ({queryKey, signal}) => {
      const {data} = await finishSignInApiSessionCallbackGet({
        ...options,
        ...queryKey[0],
        signal,
        throwOnError: true,
      });
      return data;
    },
    queryKey: finishSignInApiSessionCallbackGetQueryKey(options),
  });
