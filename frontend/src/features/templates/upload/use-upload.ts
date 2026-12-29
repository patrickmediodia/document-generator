/* Uploads one file, and says how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {
  useMutation,
  useMutationState,
  useQueryClient,
} from '@tanstack/react-query';

import {unlessRunning} from '@/components/unless-running';
import {isolated} from '@/lib/isolate-name';
import {failureOf} from '@/lib/api-failure';

import {checkFiles} from './check-files';
import {describeUpload} from '../messages/describe-upload';
import type {GalleryMessage} from '../messages/gallery-message';
import type {TemplateSummary} from '../template-answers';
import {useGallerySession} from '../gallery-context';
import {useTemplateLists} from '../template-lists';
import {uploadTemplate} from '../templates-api';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../gallery/use-gallery-refs';

export const progressText = 'Checking the document for fields…';

const mutationKey = ['upload'];

interface UploadOptions {
  refs: GalleryRefs;
  onStart: () => void;
  onFinish: (message: GalleryMessage, added?: TemplateSummary) => void;
}

interface Sending extends Upload {
  afterNoAnswer: boolean;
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
  const {watchBin} = useGallerySession().messages;
  const {refresh} = useTemplateLists();
  const [fileName] = useMutationState({
    filters: {mutationKey, status: 'pending'},
    select: ({state: {variables}}) =>
      typeof variables === 'object' &&
      variables !== null &&
      'file' in variables &&
      variables.file instanceof File
        ? variables.file.name
        : undefined,
  });
  const {announce} = useAnnounce();
  const {mutate} = useMutation({
    mutationKey,
    onMutate: watchBin,
    mutationFn: async (upload: Sending) =>
      uploadTemplate(upload, new AbortController().signal),
    onSuccess(data, {afterNoAnswer, ...upload}, {removed}) {
      const isBinned = data.deletedAt !== undefined;
      if (isBinned && removed.has(data.summary.id)) {
        return;
      }
      const added = isBinned ? undefined : data.summary;
      const result = {kind: 'ok', data} as const;
      onFinish(describeUpload(upload, result, afterNoAnswer), added);
    },
    onError(error, {afterNoAnswer, ...upload}) {
      const failure = failureOf(error);
      if (failure.kind !== 'cancelled') {
        onFinish(describeUpload(upload, failure, afterNoAnswer));
      }
    },
    onSettled(...[, , , check]) {
      check?.stop();
      refresh();
    },
  });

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
    mutate({...upload, afterNoAnswer});
  }

  return {
    fileName,
    start([first, ...others]) {
      if (!first) {
        return;
      }
      unlessRunning(client, {mutationKey}, () => {
        begin();
        const checked = checkFiles([first, ...others]);
        if ('refused' in checked) {
          onFinish(checked.refused);
        } else {
          send(checked.upload, false);
        }
      });
    },
    retry(upload, afterNoAnswer) {
      unlessRunning(client, {mutationKey}, () => {
        begin();
        send(upload, afterNoAnswer);
      });
    },
  };
}
