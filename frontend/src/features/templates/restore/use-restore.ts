/* Brings templates back from the recycle bin, and says how that went. */
import type {TemplateName} from '@/api/types.gen';

import {restored, failed, purged} from '../messages/describe-change';
import type {GalleryMessage, RestoreAction} from '../messages/gallery-message';
import type {TemplateDetails} from '../template-answers';
import {useGallerySession} from '../gallery-context';
import {useTemplateLists} from '../template-lists';
import {restoreTemplate} from '../templates-api';
import {useTemplateMutation} from '../use-template-mutation';

interface RestoreOptions {
  onRestored: (details: TemplateDetails, asked: TemplateName) => void;
  /** It was deleted for good meanwhile. */
  onPurged: (templateId: string) => void;
  show: (message: GalleryMessage<RestoreAction>) => void;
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
  const {leftBin} = useGallerySession().messages;
  const {addToGallery} = useTemplateLists();
  const {pending, run} = useTemplateMutation({
    action: 'restore',
    send: restoreTemplate,
    onSuccess(details, template) {
      const {name} = details.summary;
      leftBin(template.id);
      addToGallery(details.summary);
      onRestored(details, template);
      show(restored(template, name));
    },
    onError(failure, template) {
      if (failure.kind === 'refused' && failure.code === 'template_not_found') {
        leftBin(template.id);
        onPurged(template.id);
        show(purged(template.name));
      } else {
        show(failed('restore', template, failure));
      }
    },
  });

  return {restoring: pending, restore: run};
}
