/* The actions and templates a gallery message refers to. */
import type {TemplateName} from '@/api/types.gen';
import type {Message} from '@/components/message';

import type {Upload} from '../templates-api';

export interface RestoreAction {
  kind: 'restore';
  template: TemplateName;
}
export type GalleryAction =
  | RestoreAction
  | {kind: 'delete' | 'undo'; template: TemplateName}
  | {kind: 'choose'}
  | {kind: 'upload'; upload: Upload; unanswered: boolean}
  | {kind: 'show'; template: TemplateName; upload: Upload};

export interface GalleryMessage<
  Action = GalleryAction,
> extends Message<Action> {
  about: 'upload' | 'change';
  card?: string;
  movesCards?: boolean;
  binnedId?: string;
  focusSearch?: boolean;
}
