import {useAnnounce} from '@fluentui/react-components';
import {useRef, useState} from 'react';

import {checkFiles} from './check-files';
import {describeUpload} from './describe-upload';
import type {ResultMessage} from './result-message';
import type {TemplateSummary} from './template-answers';
import {uploadTemplate} from './templates-api';
import type {Upload} from './templates-api';
import {useRequestSignal} from './use-request-signal';

export const progressText = 'Checking the document for fields…';

interface UploadEvents {
  onStart: () => void;
  onFinish: (message: ResultMessage, added?: TemplateSummary) => void;
}

interface UploadControl {
  /** The name of the file being uploaded, if one is. */
  fileName: string | undefined;
  /** Checks the chosen files and uploads them. Ignored during an upload. */
  start: (files: readonly File[]) => void;
  retry: (upload: Upload) => void;
}

export function useUpload({onStart, onFinish}: UploadEvents): UploadControl {
  const [fileName, setFileName] = useState<string>();
  // State alone would let a second file in before the page renders again.
  const sendingRef = useRef(false);
  const newSignal = useRequestSignal();
  const {announce} = useAnnounce();

  async function send(upload: Upload) {
    sendingRef.current = true;
    setFileName(upload.file.name);
    announce(`Uploading ${upload.file.name}. ${progressText}`, {polite: true});

    const result = await uploadTemplate(upload, newSignal());
    if (result.kind === 'cancelled') {
      return;
    }
    sendingRef.current = false;
    setFileName(undefined);
    onFinish(
      describeUpload(upload, result),
      result.kind === 'ok' ? result.data.summary : undefined,
    );
  }

  return {
    fileName,
    start([first, ...others]) {
      if (sendingRef.current || !first) {
        return;
      }
      onStart();
      const checked = checkFiles([first, ...others]);
      if ('refused' in checked) {
        onFinish(checked.refused);
      } else {
        void send(checked.upload);
      }
    },
    retry(upload) {
      if (!sendingRef.current) {
        onStart();
        void send(upload);
      }
    },
  };
}
