/* Connects the result bar to the page: its actions and where focus goes. */
import type {ReactElement} from 'react';

import {ResultBar} from './result-bar';
import type {Recovery, ResultMessage} from './result-message';
import type {Upload} from './templates-api';
import type {GalleryRefs} from './use-gallery-refs';

interface PageResultProps {
  refs: GalleryRefs;
  message: ResultMessage;
  onClear: () => void;
  onChooseFile: () => void;
  onRetryUpload: (upload: Upload) => void;
  onRefreshList: () => void;
}

export function PageResult({
  refs: {resultRef, uploadButtonRef, headingRef},
  message,
  onClear,
  onChooseFile,
  onRetryUpload,
  onRefreshList,
}: PageResultProps): ReactElement {
  function recover(recovery: Recovery) {
    if (recovery.action === 'choose') {
      onChooseFile();
    } else if (recovery.action === 'retry') {
      headingRef.current?.focus();
      onRetryUpload(recovery.upload);
    } else {
      onClear();
      onRefreshList();
    }
  }

  return (
    <ResultBar
      ref={resultRef}
      result={message}
      onDismiss={() => {
        uploadButtonRef.current?.focus();
        onClear();
      }}
      onRecover={recover}
      onShowAll={() => resultRef.current?.focus()}
    />
  );
}
