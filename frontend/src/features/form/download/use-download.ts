/* Asks for the document, saves it, and remembers how that went. */
import {useAnnounce} from '@fluentui/react-components';
import {useCallback, useState} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';
import {isDeleted} from '@/lib/is-deleted';
import type {ApiResult} from '@/lib/request-api';

import {answersToSend} from '../answers';
import type {Answers} from '../answers';
import {createDocument} from '../form-api';
import type {DocumentFormat} from '../form-api';
import type {FormField} from '../form-template';
import {saveFile} from './save-file';

export type Outcome =
  /** The form has fields to correct, so nothing was sent. */
  | {kind: 'invalid'; count: number}
  /** The file holds these answers, which may have changed meanwhile. */
  | {kind: 'saved'; fileName: string; answers: Answers}
  | {kind: 'refused'; reason: string}
  | {kind: 'unanswered'}
  /** The template was deleted meanwhile. */
  | {kind: 'gone'};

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
  return isDeleted(result.code)
    ? {kind: 'gone'}
    : {kind: 'refused', reason: result.message};
}

const extensions: Record<DocumentFormat, string> = {word: 'docx', pdf: 'pdf'};

interface Download {
  result: Result | undefined;
  isPreparing: boolean;
  /** The kind asked for last, which a preparation and its result are about. */
  format: DocumentFormat;
  /** The template turned out to be deleted. */
  isGone: boolean;
  send: (answers: Answers, format: DocumentFormat) => void;
  report: (outcome: Outcome) => void;
  /** Takes the result off the screen. */
  dismiss: () => void;
  /** Gives up on a document that is being made. */
  cancel: () => void;
}

interface DownloadTarget {
  templateId: string;
  templateName: string;
  fields: readonly FormField[];
  onSaved: (answers: Answers) => void;
}

export function useDownload({
  templateId,
  templateName,
  fields,
  onSaved,
}: DownloadTarget): Download {
  const [latest, setLatest] = useState<{id: number; outcome?: Outcome}>({
    id: 0,
  });
  const {id, outcome} = latest;
  const [isPreparing, setIsPreparing] = useState(false);
  const [format, setFormat] = useState<DocumentFormat>('word');
  const [isGone, setIsGone] = useState(false);
  const {newSignal, abort} = useRequestSignal();
  const {announce} = useAnnounce();

  function report(next: Outcome) {
    setLatest((last) => ({id: last.id + 1, outcome: next}));
  }

  const dismiss = useCallback(() => setLatest((last) => ({id: last.id})), []);

  async function send(answers: Answers, asked: DocumentFormat) {
    dismiss();
    setFormat(asked);
    setIsPreparing(true);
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
    // Only a document shows that a deleted template is back. A failed request
    // says nothing about it.
    if (next.kind === 'gone' || next.kind === 'saved') {
      setIsGone(next.kind === 'gone');
    }
    setIsPreparing(false);
    report(next);
  }

  return {
    result: outcome && {id, outcome},
    isPreparing,
    format,
    isGone,
    send(answers, asked) {
      void send(answers, asked);
    },
    report,
    dismiss,
    cancel: abort,
  };
}
