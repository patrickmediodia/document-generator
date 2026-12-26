/* Asks for the document, saves it, and remembers how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {useCallback, useState} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';
import type {ApiResult} from '@/lib/request-api';

import {answersToSend} from '../answers';
import type {Answers} from '../answers';
import {createDocument} from '../form-api';
import type {DocumentFormat} from '../form-api';
import type {FormField} from '../form-template';
import {useCurrentState} from '../use-current-state';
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

function toOutcome(
  result: Exclude<ApiResult<Blob>, {kind: 'cancelled'}>,
  fileName: string,
  answers: Answers,
): Outcome {
  if (result.kind === 'ok') {
    return {kind: 'saved', fileName, answers};
  }
  if (result.kind === 'unanswered') {
    return {kind: 'unanswered'};
  }
  if (result.code === 'template_in_recycle_bin') {
    const {sameName} = result;
    return {kind: 'binned', ...(sameName && {sameName})};
  }
  return result.code === 'template_not_found'
    ? {kind: 'gone'}
    : {kind: 'refused', reason: result.message};
}

const extensions: Record<DocumentFormat, string> = {word: 'docx', pdf: 'pdf'};

interface Download {
  result: Result | undefined;
  isPreparing: boolean;
  /** The same at this moment, also before it is drawn. */
  readIsPreparing: () => boolean;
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
  const [isPreparing, setPreparing, readIsPreparing] = useCurrentState(false);
  const [isRestoring, setIsRestoring] = useState(false);
  const [format, setFormat] = useState<DocumentFormat>('word');
  const [isGone, setIsGone] = useState(false);
  const {newSignal, abort} = useRequestSignal();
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

  async function send(answers: Answers, asked: DocumentFormat) {
    dismiss();
    setFormat(asked);
    setPreparing(() => true);
    announce('Preparing…', {polite: true});

    const answer = await createDocument(
      {id: templateId, format: asked},
      answersToSend(fields, answers),
      newSignal(),
    );
    if (answer.kind === 'cancelled') {
      return;
    }
    const fileName = `${templateName}.${extensions[asked]}`;
    if (answer.kind === 'ok') {
      saveFile(answer.data, fileName);
      onSaved(answers);
    }
    const next = toOutcome(answer, fileName, answers);
    setPreparing(() => false);
    report(next);
  }

  return {
    result: outcome && {id, outcome},
    isPreparing,
    readIsPreparing,
    preparing: preparingOf(isRestoring, isPreparing, format),
    noteRestore: () => setIsRestoring(true),
    format,
    isGone,
    send(answers, asked) {
      void send(answers, asked);
    },
    report,
    dismiss,
    dismissStale,
    cancel: abort,
  };
}
