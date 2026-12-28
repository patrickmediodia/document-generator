/* Asks for the document, saves it, and remembers how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {useMutation} from '@tanstack/react-query';
import {useCallback, useEffect, useRef, useState} from 'react';

import {dataOf, failureOf} from '@/lib/request-api';
import type {Failure} from '@/lib/request-api';

import {answersToSend} from '../answers';
import type {Answers} from '../answers';
import {createDocument} from '../form-api';
import type {DocumentFormat} from '../form-api';
import type {FormField} from '../form-template';
import type {BinOutcome} from '../use-restore-template';
import {saveFile} from './save-file';

export type Outcome =
  /** The form has fields to correct, so nothing was sent. */
  | {kind: 'invalid'; count: number}
  /** The file holds these answers, which may have changed meanwhile. */
  | {kind: 'saved'; fileName: string; answers: Answers}
  | {kind: 'refused'; reason: string}
  | {kind: 'unanswered'}
  /** The template was deleted for good meanwhile. */
  | {kind: 'gone'}
  | BinOutcome;

/** The outcomes that show that the template can or cannot be filled. */
const showsWhetherGone: Partial<Record<Outcome['kind'], boolean>> = {
  gone: true,
  binned: true,
  purged: true,
  saved: false,
  restored: false,
};

/** An outcome with a number that is new for every one. */
interface Result {
  id: number;
  outcome: Outcome;
}

function toOutcome(failure: Exclude<Failure, {kind: 'cancelled'}>): Outcome {
  if (failure.kind === 'unanswered') {
    return {kind: 'unanswered'};
  }
  if (failure.code === 'template_in_recycle_bin') {
    const {sameName} = failure;
    return {kind: 'binned', ...(sameName && {sameName})};
  }
  return failure.code === 'template_not_found'
    ? {kind: 'gone'}
    : {kind: 'refused', reason: failure.message};
}

const extensions: Record<DocumentFormat, string> = {word: 'docx', pdf: 'pdf'};

interface Download {
  result: Result | undefined;
  isPreparing: boolean;
  /**
   * The kind of file being made. Null while a restore runs, whose answer a
   * download would replace, so none can be asked for either.
   */
  preparing: DocumentFormat | null | undefined;
  /** A restore has started. Its report ends it. */
  noteRestore: () => void;
  /** The kind asked for last, which a preparation and its result are about. */
  format: DocumentFormat;
  /** The template turned out to be deleted. */
  isGone: boolean;
  send: (answers: Answers, format: DocumentFormat) => void;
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
  onSaved: (answers: Answers) => void;
  /** What to say from the start. */
  restored: Outcome | undefined;
}

/** A document to ask for. */
interface Asked {
  format: DocumentFormat;
  /** The answers in the form, which the message about the file keeps. */
  answers: Answers;
  signal: AbortSignal;
}

/** Makes one document at a time, and gives up on it when the form is left. */
function useDocument({
  templateId,
  templateName,
  fields,
  onSaved,
  report,
}: Omit<DownloadTarget, 'restored'> & {report: (outcome: Outcome) => void}) {
  const sentRef = useRef<AbortController>(null);
  const cancel = useCallback(() => sentRef.current?.abort(), []);
  useEffect(() => cancel, [cancel]);
  const {mutate, isPending} = useMutation({
    // The answers are kept no longer than the form.
    gcTime: 0,
    mutationFn: async ({format, answers, signal}: Asked) =>
      dataOf(
        await createDocument(
          {id: templateId, format},
          answersToSend(fields, answers),
          signal,
        ),
      ),
    onSuccess(file, {format, answers}) {
      const fileName = `${templateName}.${extensions[format]}`;
      saveFile(file, fileName);
      onSaved(answers);
      report({kind: 'saved', fileName, answers});
    },
    onError(error) {
      const failure = failureOf(error);
      if (failure.kind !== 'cancelled') {
        report(toOutcome(failure));
      }
    },
  });

  return {
    isPreparing: isPending,
    make: (answers: Answers, format: DocumentFormat) => {
      sentRef.current = new AbortController();
      mutate({format, answers, signal: sentRef.current.signal});
    },
    cancel,
  };
}

export function useDownload({
  templateId,
  templateName,
  fields,
  onSaved,
  restored,
}: DownloadTarget): Download {
  const [latest, setLatest] = useState<{id: number; outcome?: Outcome}>({
    id: 0,
    ...(restored && {outcome: restored}),
  });
  const {id, outcome} = latest;
  const [isRestoring, setIsRestoring] = useState(false);
  const [format, setFormat] = useState<DocumentFormat>('word');
  const [isGone, setIsGone] = useState(false);
  const {announce} = useAnnounce();

  function report(next: Outcome) {
    setIsRestoring(false);
    // Other outcomes, such as a failed request, say nothing about it.
    setIsGone((last) => showsWhetherGone[next.kind] ?? last);
    setLatest((last) => ({id: last.id + 1, outcome: next}));
  }

  const dismiss = useCallback(() => setLatest((last) => ({id: last.id})), []);
  const dismissStale = useCallback(
    () =>
      setLatest((last) =>
        last.outcome?.kind === 'binned' ||
        // A second try may be running, and its answer is heard here.
        last.outcome?.kind === 'restoreFailed'
          ? last
          : {id: last.id},
      ),
    [],
  );

  const {isPreparing, make, cancel} = useDocument({
    templateId,
    templateName,
    fields,
    onSaved,
    report,
  });

  return {
    result: outcome && {id, outcome},
    isPreparing,
    preparing: preparingOf(isRestoring, isPreparing, format),
    noteRestore: () => setIsRestoring(true),
    format,
    isGone,
    send(answers, asked) {
      dismiss();
      setFormat(asked);
      announce('Preparing…', {polite: true});
      make(answers, asked);
    },
    report,
    dismiss,
    dismissStale,
    cancel,
  };
}
