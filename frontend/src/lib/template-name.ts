/* Reads the ID and name that the API gives of another template. */
import type {components} from '@/api-types';

import {isRecord} from './read-json';

export type TemplateName = components['schemas']['TemplateName'];

export function readTemplateName(value: unknown): TemplateName | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const {id, name} = value;
  return typeof id === 'string' && typeof name === 'string'
    ? {id, name}
    : undefined;
}
