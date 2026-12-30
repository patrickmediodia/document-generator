// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import {type DefaultError, queryOptions} from '@tanstack/react-query';

import {client} from '../client.gen';
import {
  finishSignInApiSessionCallbackGet,
  getAttachment,
  getSessionApiSessionGet,
  getTemplate,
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
  GetSessionApiSessionGetData,
  GetSessionApiSessionGetError,
  GetSessionApiSessionGetResponse,
  GetTemplateData,
  GetTemplateError,
  GetTemplateResponse,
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

export const getAttachmentQueryKey = (options: Options<GetAttachmentData>) =>
  createQueryKey('getAttachment', options);

/**
 * Get Attachment
 *
 * Navigate a same-origin iframe on the configured public host with exactly one valid __Host-session cookie. No X-Document-Account header is needed. Immediately before sending bytes the server atomically checks that the original POST session is still live for the original account and claims the file once. The ID, an account tag or a different session for the same account cannot authorize release. A foreign request leaves the original operation and session untouched. Never log the ID or file URL. No redirects, range resumes, HEAD claims or retries. Errors carry no file or Content-Disposition header.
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
 * For a browser to open, not to fetch. Leads to the provider, and in the end to the page at `/`. If signing in fails, the page's address has `sign_in` with `failed`, `not_allowed` or `unavailable`. Without sign-in, it leads to the page at once.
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
