/* Asks for the document, saves it, and remembers how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {useMutation, useQueryClient} from '@tanstack/react-query';
import {
  useCallback,
  useEffect,
  useInsertionEffect,
  useRef,
  useState,
} from 'react';

import {useLatestMessage} from '@/components/message';
import {forgetCleared, wereCleared} from '@/lib/answers-at-risk';
import {downloadWork} from '@/lib/work-account';
import {failureOf} from '@/lib/api-failure';
import type {Failure} from '@/lib/api-failure';

import {answersToSend} from '../answers';
import type {FormValues} from '../answers';
import {createDocument} from '../form-api';
import type {DocumentFormat} from '@/api/types.gen';
import type {FormField} from '../form-template';
import {useRestoreTemplate} from '../use-restore-template';
import type {BinOutcome} from '../use-restore-template';

export type Outcome =
  /** The form has fields to correct, so nothing was sent. */
  | {kind: 'invalid'; count: number}
  | {kind: 'requested'; hasLaterChanges: boolean}
  | {kind: 'uncertain'}
  | {kind: 'accountChanged'}
  | {kind: 'saved'; fileName: string}
  | {kind: 'failed'; reason: string | undefined}
  | BinOutcome;

/** The outcomes that show that the template can or cannot be filled. */
const showsWhetherGone: Partial<Record<Outcome['kind'], boolean>> = {
  binned: true,
  purged: true,
  saved: false,
  requested: false,
  restored: false,
};

function toOutcome(failure: Exclude<Failure, {kind: 'cancelled'}>): Outcome {
  if (failure.kind === 'unanswered') {
    return {kind: 'failed', reason: undefined};
  }
  if (failure.code === 'template_in_recycle_bin') {
    const {sameName} = failure;
    return {kind: 'binned', ...(sameName && {sameName})};
  }
  return failure.code === 'template_not_found'
    ? {kind: 'purged'}
    : {kind: 'failed', reason: failure.message};
}

const extensions: Record<DocumentFormat, string> = {word: 'docx', pdf: 'pdf'};

interface Download {
  id: number;
  outcome: Outcome | undefined;
  isPreparing: boolean;
  isPreparingNow: () => boolean;
  /**
   * The kind of file being made. Null while a restore runs, whose answer a
   * download would replace, so none can be asked for either.
   */
  preparing: DocumentFormat | null | undefined;
  restore: () => void;
  isRestoring: boolean;
  restoreRunning: () => boolean;
  /** The kind asked for last, which a preparation and its result are about. */
  format: DocumentFormat;
  /** The template turned out to be deleted. */
  isGone: boolean;
  send: (answers: FormValues, format: DocumentFormat) => void;
  report: (outcome: Outcome) => void;
  /** Takes the result off the screen. */
  dismiss: () => void;
  /** Takes it off unless the template is still in the recycle bin. */
  dismissStale: () => void;
  /** Gives up on a document that is being made. */
  cancel: () => void;
}

function preparingOf(
  isRestoring: boolean,
  isPreparing: boolean,
  format: DocumentFormat,
) {
  if (isRestoring) {
    return null;
  }
  return isPreparing ? format : undefined;
}

interface DownloadTarget {
  templateId: string;
  templateName: string;
  fields: readonly FormField[];
  getValues: () => FormValues;
  onSaved: (answers: FormValues) => void;
  /** What to say from the start. */
  restored: Outcome | undefined;
}

interface Asked extends ReturnType<typeof downloadWork> {
  format: DocumentFormat;
  answers: FormValues;
}

function saveFile(file: Blob, name: string): void {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  // The browser reads the file after the click has been handled.
  setTimeout(() => URL.revokeObjectURL(link.href), 0);
}

function useDocument({
  templateId,
  templateName,
  fields,
  getValues,
  onSaved,
  report,
}: Omit<DownloadTarget, 'restored'> & {report: (outcome: Outcome) => void}) {
  const sentRef = useRef<AbortController>(null);
  const cancel = useCallback(() => sentRef.current?.abort(), []);
  // Unlike an effect, this is not cleaned up when a failed check hides the form.
  useInsertionEffect(() => cancel, [cancel]);
  const client = useQueryClient();
  const mutationKey = ['document', templateId];
  const {mutate, isPending} = useMutation({
    mutationKey,
    // The answers are kept no longer than the form.
    gcTime: 0,
    mutationFn: async ({format, answers, signal, verify}: Asked) =>
      createDocument({id: templateId, format}, answersToSend(fields, answers), {
        signal,
        verify,
      }),
    onSuccess(file, {format, answers, signal}) {
      if (signal.aborted) {
        return;
      }
      if (!file) {
        const now = getValues();
        report({
          kind: 'requested',
          hasLaterChanges: fields.some(({name}) => answers[name] !== now[name]),
        });
        return;
      }
      const fileName = `${templateName}.${extensions[format]}`;
      saveFile(file, fileName);
      onSaved(answers);
      report({kind: 'saved', fileName});
    },
    onError(error, {signal, verify, recheck}) {
      if (signal.aborted) {
        return;
      }
      const failure = failureOf(error);
      const unanswered = verify !== undefined && failure.kind === 'unanswered';
      if (unanswered) {
        recheck?.();
      }
      // Cancelled here means that a failed check kept the file from being saved.
      report(
        unanswered || failure.kind === 'cancelled'
          ? {kind: 'uncertain'}
          : toOutcome(failure),
      );
    },
  });

  return {
    isPreparing: isPending,
    isPreparingNow: () => client.isMutating({mutationKey}) > 0,
    make: (answers: FormValues, format: DocumentFormat) => {
      if (!sentRef.current || sentRef.current.signal.aborted) {
        sentRef.current = new AbortController();
      }
      mutate({
        format,
        answers,
        ...downloadWork(sentRef.current.signal, () =>
          report({kind: 'uncertain'}),
        ),
      });
    },
    cancel,
  };
}

export function useDownload({
  templateId,
  templateName,
  fields,
  getValues,
  onSaved,
  restored,
  onRenamed,
}: DownloadTarget & {onRenamed: (name: string) => void}): Download {
  const {
    id,
    message: outcome,
    show,
    clear,
  } = useLatestMessage<Outcome>(
    restored ?? (wereCleared() ? {kind: 'accountChanged'} : undefined),
  );
  // The form says it once.
  useEffect(forgetCleared, []);
  const [format, setFormat] = useState<DocumentFormat>('word');
  const [isGone, setIsGone] = useState(false);
  const {announce} = useAnnounce();

  function report(next: Outcome) {
    // Other outcomes, such as a failed request, say nothing about it.
    setIsGone((last) => showsWhetherGone[next.kind] ?? last);
    show(next);
  }

  const {isRestoring, restore, running} = useRestoreTemplate(
    templateId,
    (next) => {
      if (next.kind === 'restored') {
        onRenamed(next.name);
      }
      report(next);
    },
  );

  const {isPreparing, isPreparingNow, make, cancel} = useDocument({
    templateId,
    templateName,
    fields,
    getValues,
    onSaved,
    report,
  });

  return {
    id,
    outcome,
    isPreparing,
    isPreparingNow,
    preparing: preparingOf(isRestoring, isPreparing, format),
    isRestoring,
    restore: () => restore(templateName),
    restoreRunning: running,
    format,
    isGone,
    send(answers, asked) {
      if (isPreparingNow()) {
        return;
      }
      clear();
      setFormat(asked);
      announce('Preparing…', {polite: true});
      make(answers, asked);
    },
    report,
    dismiss: clear,
    dismissStale: useCallback(
      () =>
        clear(
          (current) =>
            current.kind !== 'binned' && current.kind !== 'restoreFailed',
        ),
      [clear],
    ),
    cancel,
  };
}
