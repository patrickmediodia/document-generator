/* Describes what happened to the document or its template. */
import type {Message} from '@/components/message';
import type {DocumentFormat, TemplateName} from '@/api/types.gen';
import {isolated} from '@/lib/isolate-name';
import {
  backWords,
  changeFailed,
  deletedForGoodWords,
} from '@/lib/template-words';

import type {BinOutcome} from '../use-restore-template';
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

function requested(format: DocumentFormat, later: boolean): FormMessage {
  return {
    intent: 'success',
    title: 'Check your browser’s downloads for your document.',
    text: [
      format === 'pdf' && 'Lines and pages can differ slightly from Word.',
      later && "This file doesn't include your latest changes.",
    ]
      .filter(Boolean)
      .join(' '),
  };
}

function describeBin(
  outcome: BinOutcome,
  {name, hasAnswers: keepsAnswers}: Context,
): FormMessage {
  switch (outcome.kind) {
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

export function describeOutcome(
  outcome: Outcome,
  context: Context,
): FormMessage {
  const {format, hasAnswers: keepsAnswers} = context;
  if (outcome.kind === 'invalid') {
    return invalid(outcome.count);
  }
  if (outcome.kind === 'requested') {
    return requested(format, outcome.hasLaterChanges);
  }
  if (outcome.kind === 'uncertain') {
    return {
      intent: 'error',
      title:
        'The download may not have worked. Check your browser’s downloads before you try again.',
      actions: [{label: 'Try again', does: 'retry'}],
    };
  }
  if (outcome.kind === 'accountChanged') {
    return {
      intent: 'warning',
      title:
        'You’re signed in with a different account, so your answers were cleared.',
    };
  }
  if (outcome.kind === 'saved') {
    return {
      intent: 'success',
      title: `${isolated(outcome.fileName)} downloaded.`,
      text: savedText(context),
    };
  }
  if (outcome.kind === 'failed') {
    return failed(format, outcome.reason, keepsAnswers);
  }
  return describeBin(outcome, context);
}
