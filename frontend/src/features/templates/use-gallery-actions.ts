/*
 * What the gallery does with files and templates, and the message about how the
 * latest of it went.
 */
import {useRef, useState} from 'react';

import {useDelete} from './delete/use-delete';
import {useFocusRestoredCard} from './focus-returned-card';
import type {RestoredCard} from './focus-returned-card';
import {useRestore} from './restore/use-restore';
import type {ResultHandlers} from './results/result-action';
import {useGallerySession} from './gallery-context';
import type {useResult} from './results/use-result';
import {useShowStored} from './results/use-show-stored';
import {useUpload} from './upload/use-upload';
import {useTemplateLists} from './template-lists';
import type {GalleryRefs} from './use-gallery-refs';

interface GalleryActions {
  result: ReturnType<typeof useResult>['result'];
  clear: () => void;
  upload: ReturnType<typeof useUpload>;
  /** What the buttons of a message do. */
  handlers: ResultHandlers;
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
  const {result, show, replace, clear} = useGallerySession().messages;
  const {
    addToGallery: add,
    removeFromGallery: remove,
    dropFoundGone,
  } = useTemplateLists();
  const deletion = useDelete({show, onDeleted: remove});
  /** Those that "Undo" was pressed for, until they are back. */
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
      show(message);
    },
  });
  const showStored = useShowStored({
    refs,
    result,
    onReveal,
    remove: dropFoundGone,
    replace,
  });

  return {
    result,
    clear,
    upload,
    handlers: {
      onChooseFile: refs.chooseFile,
      onUpload: upload.retry,
      onShowTemplate: showStored,
      onDelete: deletion.delete,
      onRestore: restoring.restore,
      onUndo(template) {
        undoneRef.current.add(template.id);
        restoring.restore(template);
      },
    },
    deleting: deletion.deleting,
    pending: new Set([...deletion.deleting, ...restoring.restoring]),
  };
}
