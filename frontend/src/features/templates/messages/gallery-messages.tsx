/* Shows upload progress and the gallery's last message above the cards. */
import type {ReactElement} from 'react';

import {MessageArea} from '@/components/message-area';
import type {LatestMessage} from '@/components/message';
import {UploadProgress} from '../upload/upload-progress';
import type {TemplateSummary} from '../template-answers';
import type {GalleryRefs} from '../use-gallery-refs';
import type {GalleryAction, GalleryMessage} from './gallery-message';

interface GalleryMessagesProps {
  templates: TemplateSummary[];
  uploadingFile: string | undefined;
  refs: GalleryRefs;
  result: LatestMessage<GalleryMessage>;
  pending: ReadonlySet<string>;
  onAction: (action: GalleryAction) => void;
}

function permitted(
  message: GalleryMessage | undefined,
  templates: TemplateSummary[],
): GalleryMessage | undefined {
  // A later list can revoke permission while a retry is on screen.
  if (!message?.actions) {
    return message;
  }
  const actions = message.actions.filter((action) => {
    if (!('does' in action) || action.does.kind !== 'delete') {
      return true;
    }
    const {template} = action.does;
    return templates.some((item) => item.id === template.id && item.may_delete);
  });
  return {...message, actions};
}

export function GalleryMessages({
  templates,
  uploadingFile,
  result: {id, message, clear},
  refs,
  pending,
  onAction,
}: GalleryMessagesProps): ReactElement {
  const onArrival =
    message?.focusSearch === true ? refs.searchRef : refs.resultRef;
  return (
    <>
      {uploadingFile !== undefined && (
        <UploadProgress fileName={uploadingFile} />
      )}
      <MessageArea
        id={id}
        message={permitted(message, templates)}
        resultRef={refs.resultRef}
        fallbackRef={message ? onArrival : refs.uploadButtonRef}
        scroll="nearest"
        onAction={onAction}
        isBusy={(action) =>
          'template' in action &&
          action.kind !== 'show' &&
          pending.has(action.template.id)
        }
        onDismiss={() => {
          refs.uploadButtonRef.current?.focus();
          clear();
        }}
      />
    </>
  );
}
