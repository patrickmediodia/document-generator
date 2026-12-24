/* Connects uploading to the page: what it changes and where focus goes. */
import type {RefObject} from 'react';

import type {GalleryRefs} from './use-gallery-refs';
import type {ResultMessage} from './result-message';
import type {TemplateSummary} from './template-answers';
import {useFileDrop} from './use-file-drop';
import {useUpload} from './use-upload';
import type {Upload} from './templates-api';

/** Moves focus to the fallback if the focused control left the page. */
function rescueFocus(fallbackRef: RefObject<HTMLElement | null>) {
  requestAnimationFrame(() => {
    if (document.activeElement === document.body) {
      fallbackRef.current?.focus();
    }
  });
}

interface PageUploadOptions {
  refs: GalleryRefs;
  /** Whether the page can take a dropped file, apart from an upload. */
  takesDrops: boolean;
  onStart: () => void;
  onFinish: (message: ResultMessage, added?: TemplateSummary) => void;
}

interface PageUpload {
  fileName: string | undefined;
  invitesDrop: boolean;
  start: (files: readonly File[]) => void;
  retry: (upload: Upload) => void;
}

export function usePageUpload({
  refs,
  takesDrops,
  onStart,
  onFinish,
}: PageUploadOptions): PageUpload {
  const {fileName, start, retry} = useUpload({
    onStart() {
      // The old message goes away, so focus cannot stay in it.
      if (refs.resultRef.current?.contains(document.activeElement) === true) {
        refs.uploadButtonRef.current?.focus();
      }
      // The result will show at the top of the page.
      window.scrollTo({top: 0});
      onStart();
    },
    onFinish(message, added) {
      onFinish(message, added);
      // Success clears the search, which can remove the focused control.
      rescueFocus(refs.searchRef);
    },
  });
  const invitesDrop = useFileDrop(takesDrops && fileName === undefined, start);

  return {fileName, invitesDrop, start, retry};
}
