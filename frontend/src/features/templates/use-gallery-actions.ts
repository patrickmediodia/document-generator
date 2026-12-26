/*
 * What the gallery does with files and templates, and the message about how the
 * latest of it went.
 */
import {useRef, useState} from 'react';

import {useDelete} from './delete/use-delete';
import {useFocusRestoredCard} from './focus-returned-card';
import type {RestoredCard} from './focus-returned-card';
import type {useTemplateList} from './gallery/use-template-list';
import {useRestore} from './restore/use-restore';
import type {ResultHandlers} from './results/result-action';
import {useResult} from './results/use-result';
import {useShowStored} from './results/use-show-stored';
import {useUpload} from './upload/use-upload';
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
  {add, remove, refresh}: ReturnType<typeof useTemplateList>,
  /** Makes sure that no search hides a card. */
  onReveal: () => void,
): GalleryActions {
  const {result, show, replace, clear} = useResult();
  const moves = {onFailed: refresh, show};
  const deletion = useDelete({...moves, onDeleted: remove});
  /** Those that "Undo" was pressed for, until they are back. */
  const undoneRef = useRef(new Set<string>());
  const [restored, setRestored] = useState<RestoredCard>();
  useFocusRestoredCard(restored, refs.resultRef);
  const restoring = useRestore({
    ...moves,
    onRestored({summary}, {name}) {
      add(summary);
      const isRenamed = summary.name !== name;
      // The template that has its name now may be new to the list.
      if (isRenamed) {
        refresh();
      }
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
      // The template that has a deleted one's name may be new to the list.
      if (message.kind === 'inRecycleBin' && message.sameName) {
        refresh();
      }
    },
  });
  const showStored = useShowStored({
    refs,
    result,
    onReveal,
    remove,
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
