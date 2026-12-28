/* Moves templates to the recycle bin, and says how that went. */
import type {TemplateName} from '@/api/types.gen';

import {failureMessage} from '../results/failure-message';
import type {ResultMessage} from '../results/result-message';
import {deleteTemplate} from '../templates-api';
import {useTemplateMutation} from '../use-template-mutation';

interface DeleteOptions {
  onDeleted: (templateId: string) => void;
  /** What became of the template is not known. */
  onFailed: () => void;
  show: (message: ResultMessage) => void;
}

interface Delete {
  deleting: ReadonlySet<string>;
  delete: (template: TemplateName) => void;
}

export function useDelete({onDeleted, onFailed, show}: DeleteOptions): Delete {
  const {pending, run} = useTemplateMutation({
    action: 'delete',
    send: deleteTemplate,
    onSuccess(_nothing, template) {
      onDeleted(template.id);
      show({kind: 'binned', template});
    },
    onError(failure, template) {
      if (failure.kind === 'refused' && failure.code === 'template_not_found') {
        onDeleted(template.id);
        show({kind: 'purged', name: template.name});
      } else {
        show(failureMessage('delete', template, failure));
        onFailed();
      }
    },
  });

  return {deleting: pending, delete: run};
}
