/* Loads a fresh template and its form together. */
import {noop} from '@tanstack/react-query';
import {createFileRoute} from '@tanstack/react-router';

import {askAgain} from '@/components/ask-again';
import {formTemplateQuery} from '@/features/form/form-template-query';
import {galleryQuery} from '@/features/templates/template-lists';
import {isTemplateId} from '@/lib/addresses';

export const Route = createFileRoute('/_library/templates/$templateId')({
  loader: ({context, params: {templateId}, preload}) => {
    void import('@/features/form/form-page').catch(noop);
    if (
      !preload &&
      isTemplateId(templateId) &&
      !context.isTemplateOpen(templateId)
    ) {
      const {queryClient} = context;
      const query = formTemplateQuery(templateId);
      queryClient.removeQueries({queryKey: query.queryKey});
      void queryClient.query(query).catch(noop);
    }
  },
  onLeave: ({context}) => askAgain(context.queryClient, galleryQuery.queryKey),
});
