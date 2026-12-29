/* Describes moving a template to or from the bin and deleting it for good. */
import type {TemplateName} from '@/api/types.gen';
import {isolated} from '@/lib/isolate-name';
import type {Failure} from '@/lib/api-failure';
import {
  backWords,
  changeFailed,
  deletedForGoodWords,
} from '@/lib/template-words';

import type {GalleryMessage} from './gallery-message';

export function deleted(template: TemplateName): GalleryMessage {
  return {
    about: 'change',
    movesCards: true,
    intent: 'success',
    title: `"${isolated(template.name)}" is in the recycle bin.`,
    text: 'You can restore it for 30 days.',
    actions: [{label: 'Undo', does: {kind: 'undo', template}}],
  };
}

export function restored(
  template: TemplateName,
  name: string,
): GalleryMessage<never> {
  return {
    about: 'change',
    movesCards: true,
    card: template.id,
    intent: 'success',
    ...backWords(template.name, name),
  };
}

export function purged(name: string): GalleryMessage<never> {
  return {about: 'change', intent: 'info', ...deletedForGoodWords(name)};
}

export function leftBin(name: string, removed: boolean): GalleryMessage<never> {
  return removed
    ? {
        about: 'change',
        intent: 'success',
        title: deletedForGoodWords(name).title,
      }
    : {
        about: 'change',
        intent: 'info',
        title: `"${isolated(name)}" is no longer in the recycle bin.`,
        text: 'The list is up to date now.',
      };
}

export function denied(name: string, reason: string): GalleryMessage<never> {
  return {
    about: 'change',
    intent: 'error',
    ...changeFailed('delete', name, reason),
  };
}

export function failed<Kind extends 'delete' | 'restore'>(
  kind: Kind,
  template: TemplateName,
  failure: Failure,
): GalleryMessage<{kind: Kind; template: TemplateName}> {
  return {
    about: 'change',
    intent: 'error',
    ...changeFailed(
      kind,
      template.name,
      failure.kind === 'refused' ? failure.message : undefined,
    ),
    actions: [{label: 'Try again', does: {kind, template}}],
  };
}
