/* Describes what happened to the document or its template. */
import type {Message} from '@/components/message';
import type {TemplateName} from '@/api/types.gen';
import {isolated} from '@/lib/isolate-name';
import {
  backWords,
  changeFailed,
  deletedForGoodWords,
} from '@/lib/template-words';

import type {DocumentFormat} from '../form-api';
import type {Outcome} from './use-download';

type FormMessage = Message<'retry' | 'restore'>;

function binned(
  sameName: TemplateName | undefined,
  keepsAnswers: boolean,
): FormMessage {
  const why = sameName
    ? `Another template is called "${isolated(sameName.name)}" now, and may have replaced this one.`
    : "The document can't be made.";
  return {
    intent: 'warning',
    title: 'This template is in the recycle bin.',
    text: keepsAnswers ? `${why} Your answers are still here.` : why,
    actions: sameName
      ? [
          {
            label: 'Open current',
            isPrimary: true,
            link: {
              to: '/templates/$templateId',
              params: {templateId: sameName.id},
            },
          },
          {label: 'Restore old', does: 'restore'},
        ]
      : [{label: 'Restore template', does: 'restore', isPrimary: true}],
  };
}

function savedText({format, hasAnswers, hasLaterChanges}: Context) {
  const word = "Find it in your browser's downloads.";
  const wordText = hasAnswers
    ? `${word} Your answers are still here if you want to change something.`
    : word;
  const text =
    format === 'pdf'
      ? 'Lines and pages can differ slightly from Word.'
      : wordText;
  return hasLaterChanges
    ? `${text} This file doesn't include your latest changes.`
    : text;
}

interface Context {
  format: DocumentFormat;
  name: string;
  hasAnswers: boolean;
  hasLaterChanges: boolean;
}

function invalid(count: number): FormMessage {
  const field = count === 1 ? 'field' : 'fields';
  return {
    intent: 'error',
    title: `Check ${count} ${field}.`,
    text: `Correct the marked ${field}, then download again.`,
  };
}

function failed(
  format: DocumentFormat,
  reason: string | undefined,
  keepsAnswers: boolean,
): FormMessage {
  const noAnswer = "The app didn't respond.";
  return {
    intent: 'error',
    title:
      format === 'pdf'
        ? "Couldn't make the PDF."
        : "Couldn't make the document.",
    text:
      reason ??
      (keepsAnswers ? `${noAnswer} Your answers are still here.` : noAnswer),
    actions: [{label: 'Try again', does: 'retry'}],
  };
}

function restored(oldName: string, name: string): FormMessage {
  const {title, text} = backWords(oldName, name);
  const next = 'You can download your document now.';
  return {
    intent: 'success',
    title,
    text: text === undefined ? next : `${text} ${next}`,
  };
}

function purged(name: string, keepsAnswers: boolean): FormMessage {
  const {title, text} = deletedForGoodWords(name);
  return {
    intent: 'warning',
    title,
    text: keepsAnswers
      ? `${text} Copy any answers you need before you leave.`
      : text,
    actions: [{label: 'Back to templates', link: {to: '/'}}],
  };
}

export function describeOutcome(
  outcome: Outcome,
  context: Context,
): FormMessage {
  const {format, name, hasAnswers: keepsAnswers} = context;
  switch (outcome.kind) {
    case 'invalid':
      return invalid(outcome.count);
    case 'requested':
      return {
        intent: 'success',
        title: 'Download requested. Check your browser’s downloads.',
        text: [
          format === 'pdf' && 'Lines and pages can differ slightly from Word.',
          context.hasLaterChanges &&
            "This file doesn't include your latest changes.",
        ]
          .filter(Boolean)
          .join(' '),
      };
    case 'saved':
      return {
        intent: 'success',
        title: `${isolated(outcome.fileName)} downloaded.`,
        text: savedText(context),
      };
    case 'failed':
      return failed(format, outcome.reason, keepsAnswers);
    case 'binned':
      return binned(outcome.sameName, keepsAnswers);
    case 'restored':
      return restored(outcome.oldName, outcome.name);
    case 'restoreFailed':
      return {
        intent: 'error',
        ...changeFailed('restore', name, outcome.reason),
        actions: [{label: 'Try again', does: 'restore'}],
      };
    case 'purged':
      break;
  }
  return purged(name, keepsAnswers);
}
