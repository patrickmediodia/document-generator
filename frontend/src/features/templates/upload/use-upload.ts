import {useAnnounce} from '@fluentui/react-components';
import {useRef, useState} from 'react';
import type {RefObject} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';

import {checkFiles} from './check-files';
import {describeUpload} from './describe-upload';
import type {ResultMessage} from '../results/result-message';
import type {TemplateSummary} from '../template-answers';
import {uploadTemplate} from '../templates-api';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

export const progressText = 'Checking the document for fields…';

/** Moves focus to the fallback if the focused control left the page. */
function rescueFocus(fallbackRef: RefObject<HTMLElement | null>) {
  requestAnimationFrame(() => {
    if (document.activeElement === document.body) {
      fallbackRef.current?.focus();
    }
  });
}

interface UploadOptions {
  refs: GalleryRefs;
  onStart: () => void;
  onFinish: (message: ResultMessage, added?: TemplateSummary) => void;
}

interface UploadControl {
  /** The name of the file being uploaded, if one is. */
  fileName: string | undefined;
  /** Checks the chosen files and uploads them. Ignored during an upload. */
  start: (files: readonly File[]) => void;
  /** Sends a file again. */
  retry: (upload: Upload, afterNoAnswer: boolean) => void;
}

export function useUpload({
  refs: {resultRef, uploadButtonRef, searchRef},
  onStart,
  onFinish,
}: UploadOptions): UploadControl {
  const [fileName, setFileName] = useState<string>();
  // State alone would let a second file in before the page renders again.
  const sendingRef = useRef(false);
  const newSignal = useRequestSignal();
  const {announce} = useAnnounce();

  function begin() {
    // The old message goes away, so focus cannot stay in it.
    if (resultRef.current?.contains(document.activeElement) === true) {
      uploadButtonRef.current?.focus();
    }
    // The result will show at the top of the page.
    window.scrollTo({top: 0});
    onStart();
  }

  function finish(message: ResultMessage, added?: TemplateSummary) {
    onFinish(message, added);
    // Success clears the search, which can remove the focused control.
    rescueFocus(searchRef);
  }

  async function send(upload: Upload, afterNoAnswer: boolean) {
    sendingRef.current = true;
    setFileName(upload.file.name);
    announce(`Uploading ${upload.file.name}. ${progressText}`, {polite: true});

    const result = await uploadTemplate(upload, newSignal());
    if (result.kind === 'cancelled') {
      return;
    }
    sendingRef.current = false;
    setFileName(undefined);
    finish(
      describeUpload(upload, result, afterNoAnswer),
      result.kind === 'ok' ? result.data.summary : undefined,
    );
  }

  return {
    fileName,
    start([first, ...others]) {
      if (sendingRef.current || !first) {
        return;
      }
      begin();
      const checked = checkFiles([first, ...others]);
      if ('refused' in checked) {
        finish(checked.refused);
      } else {
        void send(checked.upload, false);
      }
    },
    retry(upload, afterNoAnswer) {
      if (!sendingRef.current) {
        begin();
        void send(upload, afterNoAnswer);
      }
    },
  };
}
