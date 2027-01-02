/* Keeps the template read at opening unchanged under the person's answers. */
import {queryOptions} from '@tanstack/react-query';

import {getTemplateOptions} from '@/api/@tanstack/react-query.gen';
import {failureOf} from '@/lib/api-failure';

export function formTemplateQuery(
  templateId: string,
): ReturnType<typeof getTemplateOptions> {
  return queryOptions({
    ...getTemplateOptions({path: {template_id: templateId}}),
    staleTime: Infinity,
    retryOnMount: (query) => failureOf(query.state.error).kind === 'cancelled',
  });
}
