/* Moves templates to the recycle bin, and says how that went. */
import type {TemplateName} from '@/api/types.gen';

import {denialReason} from '../denied';
import {useTemplateLists} from '../template-lists';
import {deleted, denied, failed, purged} from '../messages/describe-change';
import type {GalleryMessage} from '../messages/gallery-message';
import {deleteTemplate} from '../templates-api';
import {useTemplateMutation} from '../use-template-mutation';

interface DeleteOptions {
  onDeleted: (templateId: string) => void;
  show: (message: GalleryMessage) => void;
}

interface Delete {
  deleting: ReadonlySet<string>;
  delete: (template: TemplateName) => void;
}

export function useDelete({onDeleted, show}: DeleteOptions): Delete {
  const {revokeDeletion} = useTemplateLists();
  const {pending, run} = useTemplateMutation({
    action: 'delete',
    send: deleteTemplate,
    onSuccess(_nothing, template) {
      onDeleted(template.id);
      show(deleted(template));
    },
    onError(failure, template) {
      const reason = denialReason(failure);
      if (reason !== undefined) {
        revokeDeletion(template.id);
        show(denied(template.name, reason));
      } else if (
        failure.kind === 'refused' &&
        failure.code === 'template_not_found'
      ) {
        onDeleted(template.id);
        show(purged(template.name));
      } else {
        show(failed('delete', template, failure));
      }
    },
  });

  return {deleting: pending, delete: run};
}
