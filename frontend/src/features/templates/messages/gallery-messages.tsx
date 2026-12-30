/* Shows upload progress and the gallery's last message above the cards. */
import type {ReactElement} from 'react';

import {MessageArea} from '@/components/message-area';
import type {LatestMessage} from '@/components/message';
import {UploadProgress} from '../upload/upload-progress';
import type {GalleryRefs} from '../gallery/use-gallery-refs';
import type {GalleryAction, GalleryMessage} from './gallery-message';

interface GalleryMessagesProps {
  uploadingFile: string | undefined;
  refs: GalleryRefs;
  result: LatestMessage<GalleryMessage>;
  pending: ReadonlySet<string>;
  onAction: (action: GalleryAction) => void;
}

export function GalleryMessages({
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
        message={message}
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
