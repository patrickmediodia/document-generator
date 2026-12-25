/*
 * What the gallery says above its cards: the upload that is running and the
 * last result.
 */
import type {ReactElement} from 'react';

import {UploadProgress} from '../upload/upload-progress';
import type {GalleryRefs} from '../use-gallery-refs';
import {ResultBar} from './result-bar';
import type {ResultHandlers} from './result-action';
import type {useResult} from './use-result';

interface GalleryMessagesProps extends ResultHandlers {
  uploadingFile: string | undefined;
  refs: GalleryRefs;
  result: ReturnType<typeof useResult>['result'];
  onClear: () => void;
}

export function GalleryMessages({
  uploadingFile,
  result,
  ...bar
}: GalleryMessagesProps): ReactElement {
  return (
    <>
      {uploadingFile !== undefined && (
        <UploadProgress fileName={uploadingFile} />
      )}
      {result && (
        <ResultBar
          // A new element for every message, so that each one is announced.
          key={result.id}
          message={result.message}
          {...bar}
        />
      )}
    </>
  );
}
