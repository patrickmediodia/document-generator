/* Uploads one file, and says how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {useMutation, useQueryClient} from '@tanstack/react-query';
import {useEffect, useRef} from 'react';

import {isolated} from '@/lib/isolate-name';
import {failureOf} from '@/lib/api-failure';

import {checkFiles} from './check-files';
import {describeUpload} from './describe-upload';
import type {ResultMessage} from '../results/result-message';
import type {TemplateSummary} from '../template-answers';
import {useTemplateLists} from '../template-lists';
import {uploadTemplate} from '../templates-api';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

export const progressText = 'Checking the document for fields…';

const mutationKey = ['upload'];

interface UploadOptions {
  refs: GalleryRefs;
  onStart: () => void;
  onFinish: (message: ResultMessage, added?: TemplateSummary) => void;
}

/** A file to send, and what ends the sending. */
interface Sending {
  upload: Upload;
  /** An earlier attempt to send this file got no answer. */
  afterNoAnswer: boolean;
  signal: AbortSignal;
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
  refs: {resultRef, uploadButtonRef},
  onStart,
  onFinish,
}: UploadOptions): UploadControl {
  const client = useQueryClient();
  const {refresh} = useTemplateLists();
  const sentRef = useRef<AbortController>(null);
  // Leaving the page gives up on the upload.
  useEffect(() => () => sentRef.current?.abort(), []);
  const {announce} = useAnnounce();
  const {mutate, isPending, variables} = useMutation({
    mutationKey,
    mutationFn: async ({upload, signal}: Sending) =>
      uploadTemplate(upload, signal),
    onSuccess(data, {upload, afterNoAnswer}) {
      // A template in the recycle bin gets no card.
      const added = data.deletedAt === undefined ? data.summary : undefined;
      const result = {kind: 'ok', data} as const;
      onFinish(describeUpload(upload, result, afterNoAnswer), added);
    },
    onError(error, {upload, afterNoAnswer}) {
      const failure = failureOf(error);
      if (failure.kind !== 'cancelled') {
        onFinish(describeUpload(upload, failure, afterNoAnswer));
      }
    },
    onSettled: () => refresh(),
  });

  // Asked anew, as the page may not be drawn since the last file.
  function isSending() {
    return client.isMutating({mutationKey}) > 0;
  }

  function begin() {
    // The old message goes away, so focus cannot stay in it.
    if (resultRef.current?.contains(document.activeElement) === true) {
      uploadButtonRef.current?.focus();
    }
    // The result will show at the top of the page.
    window.scrollTo({top: 0});
    onStart();
  }

  function send(upload: Upload, afterNoAnswer: boolean) {
    announce(`Uploading ${isolated(upload.file.name)}. ${progressText}`, {
      polite: true,
    });
    sentRef.current = new AbortController();
    mutate({upload, afterNoAnswer, signal: sentRef.current.signal});
  }

  return {
    fileName: isPending ? variables.upload.file.name : undefined,
    start([first, ...others]) {
      if (isSending() || !first) {
        return;
      }
      begin();
      const checked = checkFiles([first, ...others]);
      if ('refused' in checked) {
        onFinish(checked.refused);
      } else {
        send(checked.upload, false);
      }
    },
    retry(upload, afterNoAnswer) {
      if (!isSending()) {
        begin();
        send(upload, afterNoAnswer);
      }
    },
  };
}
