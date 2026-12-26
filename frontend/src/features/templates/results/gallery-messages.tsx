/*
 * What the gallery says above its cards: the upload that is running and the
 * last result.
 */
import type {ReactElement} from 'react';

import {UploadProgress} from '../upload/upload-progress';
import type {GalleryRefs} from '../use-gallery-refs';
import {ResultBar} from './result-bar';
import type {ResultHandlers} from './result-action';
import type {ResultMessage} from './result-message';
import type {useResult} from './use-result';

interface GalleryMessagesProps extends ResultHandlers {
  uploadingFile: string | undefined;
  refs: GalleryRefs;
  result: ReturnType<typeof useResult>['result'];
  pending: ReadonlySet<string>;
  onClear: () => void;
}

/** The messages that come from the upload of a file. */
const uploadKinds: ReadonlySet<ResultMessage['kind']> = new Set([
  'uploaded',
  'alreadyStored',
  'inLibrary',
  'inRecycleBin',
  'uploadFailed',
]);

export function GalleryMessages({
  uploadingFile,
  result,
  refs,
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
          refs={{
            resultRef: refs.resultRef,
            headingRef: refs.headingRef,
            dismissRef: refs.uploadButtonRef,
            // Where focus goes if the message removed what had it.
            fallbackRef: uploadKinds.has(result.message.kind)
              ? refs.searchRef
              : refs.resultRef,
          }}
          {...bar}
        />
      )}
    </>
  );
}
