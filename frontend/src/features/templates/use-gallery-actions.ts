/*
 * What the gallery does with files and templates, and the message about how the
 * latest of it went.
 */
import {useRef, useState} from 'react';

import {useDelete} from './delete/use-delete';
import {useFocusRestoredCard} from './focus-returned-card';
import type {RestoredCard} from './focus-returned-card';
import {useRestore} from './restore/use-restore';
import type {GalleryAction} from './messages/gallery-message';
import {useGallerySession} from './gallery-context';
import {useShowStored} from './messages/use-show-stored';
import {useUpload} from './upload/use-upload';
import {useTemplateLists} from './template-lists';
import type {GalleryRefs} from './use-gallery-refs';

interface GalleryActions {
  upload: ReturnType<typeof useUpload>;
  onAction: (action: GalleryAction) => void;
  onDelete: ReturnType<typeof useDelete>['delete'];
  /** The templates that are on their way to the recycle bin. */
  deleting: ReadonlySet<string>;
  /** Those that any request is running for. */
  pending: ReadonlySet<string>;
}

export function useGalleryActions(
  refs: GalleryRefs,
  /** Makes sure that no search hides a card. */
  onReveal: () => void,
): GalleryActions {
  const {id, show, replace, clear} = useGallerySession().messages;
  const {
    addToGallery: add,
    removeFromGallery: remove,
    dropFoundGone,
  } = useTemplateLists();
  const deletion = useDelete({show, onDeleted: remove});
  const undoneRef = useRef(new Set<string>());
  const [restored, setRestored] = useState<RestoredCard>();
  useFocusRestoredCard(restored, refs.resultRef);
  const restoring = useRestore({
    show,
    onRestored({summary}, {name}) {
      const isRenamed = summary.name !== name;
      if (undoneRef.current.delete(summary.id)) {
        onReveal();
        setRestored({templateId: summary.id, isRenamed});
      }
    },
    onPurged: remove,
  });
  const upload = useUpload({
    refs,
    onStart: clear,
    onFinish(message, added) {
      if (added) {
        add(added);
        onReveal();
      }
      show({...message, focusSearch: true});
    },
  });
  const showStored = useShowStored({
    refs,
    id,
    onReveal,
    remove: dropFoundGone,
    replace,
  });

  function onAction(action: GalleryAction) {
    switch (action.kind) {
      case 'choose':
        refs.chooseFile();
        return;
      case 'upload':
        refs.headingRef.current?.focus();
        upload.retry(action.upload, action.unanswered);
        return;
      case 'show':
        showStored(action);
        return;
      case 'delete':
        deletion.delete(action.template);
        return;
      case 'undo':
        undoneRef.current.add(action.template.id);
        break;
      case 'restore':
        break;
    }
    restoring.restore(action.template);
  }
  return {
    upload,
    onDelete: deletion.delete,
    onAction,
    deleting: deletion.deleting,
    pending: new Set([...deletion.deleting, ...restoring.restoring]),
  };
}
