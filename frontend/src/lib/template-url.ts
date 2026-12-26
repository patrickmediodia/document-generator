/* Where the API keeps the templates, in the gallery and in the recycle bin. */
import type {paths} from '@/api-types';

export const templatesPath = '/api/templates' satisfies keyof paths;

export function templateUrl(id: string): string {
  return `${templatesPath}/${encodeURIComponent(id)}`;
}

export const recycleBinPath = '/api/recycle-bin' satisfies keyof paths;

/** A template in the recycle bin. */
export function binnedUrl(id: string): string {
  return `${recycleBinPath}/${encodeURIComponent(id)}`;
}
