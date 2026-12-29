/* Brings templates back from the recycle bin, and says how that went. */
import type {TemplateName} from '@/api/types.gen';

import {failureMessage} from '../results/failure-message';
import type {ResultMessage} from '../results/result-message';
import type {TemplateDetails} from '../template-answers';
import {useTemplateLists} from '../template-lists';
import {restoreTemplate} from '../templates-api';
import {useTemplateMutation} from '../use-template-mutation';

interface RestoreOptions {
  onRestored: (details: TemplateDetails, asked: TemplateName) => void;
  /** It was deleted for good meanwhile. */
  onPurged: (templateId: string) => void;
  show: (message: ResultMessage) => void;
}

interface Restore {
  restoring: ReadonlySet<string>;
  restore: (template: TemplateName) => void;
}

export function useRestore({
  onRestored,
  onPurged,
  show,
}: RestoreOptions): Restore {
  const {addToGallery} = useTemplateLists();
  const {pending, run} = useTemplateMutation({
    action: 'restore',
    send: restoreTemplate,
    onSuccess(details, template) {
      const {name} = details.summary;
      // Also after the person has left the page that asked.
      addToGallery(details.summary);
      onRestored(details, template);
      const templateId = template.id;
      show({kind: 'restored', templateId, oldName: template.name, name});
    },
    onError(failure, template) {
      if (failure.kind === 'refused' && failure.code === 'template_not_found') {
        onPurged(template.id);
        show({kind: 'purged', name: template.name});
      } else {
        show(failureMessage('restore', template, failure));
      }
    },
  });

  return {restoring: pending, restore: run};
}
