// Generated from openapi.yaml. Do not edit.
// @ts-nocheck

import {type DefaultError, queryOptions} from '@tanstack/react-query';

import {client} from '../client.gen';
import {
  getTemplate,
  health,
  listRecycleBin,
  listTemplates,
  type Options,
} from '../sdk.gen';
import type {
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
