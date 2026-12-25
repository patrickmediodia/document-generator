/* Where the API keeps the templates. */
import type {paths} from '@/api-types';

export const templatesPath = '/api/templates' satisfies keyof paths;

export function templateUrl(id: string): string {
  return `${templatesPath}/${encodeURIComponent(id)}`;
}
