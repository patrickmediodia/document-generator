/* Says how a download went, and what to do about it. */
import {
  Button,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  MessageBarTitle,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import type {ReactElement, ReactNode} from 'react';

import {useMessageStyles} from '@/components/message-styles';
import {isolated} from '@/lib/isolate-name';
import {galleryAddress} from '@/lib/addresses';

import {areSame, hasAnswers} from '../answers';
import type {Answers} from '../answers';
import type {DocumentFormat} from '../form-api';
import type {BinOutcome} from '../use-restore-template';
import type {Outcome} from './use-download';

interface Message {
  intent: 'success' | 'warning' | 'error';
  title: string;
  text: string;
  action?: ReactNode;
}

const failedTitles: Record<DocumentFormat, string> = {
  word: "Couldn't make the document.",
  // The Word download may still work.
  pdf: "Couldn't make the PDF.",
};

function failed(
  text: string,
  format: DocumentFormat,
  onRetry: () => void,
): Message {
  return {
    intent: 'error',
    title: failedTitles[format],
    text,
    action: <Button onClick={onRetry}>Try again</Button>,
  };
}

/** The text, with what is said about the answers if the form holds any. */
function about(text: string, answers: string, keepsAnswers: boolean): string {
  return keepsAnswers ? `${text} ${answers}` : text;
}

/** The outcomes that are about the document and its template. */
type DownloadOutcome = Exclude<Outcome, BinOutcome>;

const savedTexts: Record<DocumentFormat, (keepsAnswers: boolean) => string> = {
  word: (keepsAnswers) =>
    about(
      "Find it in your browser's downloads.",
      'Your answers are still here if you want to change something.',
      keepsAnswers,
    ),
  pdf: () => 'Lines and pages can differ slightly from Word.',
};

/** The text for a saved file, which may be behind the form by now. */
function savedText(
  format: DocumentFormat,
  sent: Answers,
  answers: Answers,
): string {
  const text = savedTexts[format](hasAnswers(answers));
  return areSame(sent, answers)
    ? text
    : `${text} This file doesn't include your latest changes.`;
}

function toMessage({
  outcome,
  format,
  answers,
  onRetry,
}: Omit<DownloadMessageProps, 'onDismiss'>): Message {
  const keepsAnswers = hasAnswers(answers);
  switch (outcome.kind) {
    case 'invalid':
      return {
        intent: 'error',
        title: `Check ${outcome.count === 1 ? '1 field' : `${outcome.count} fields`}.`,
        text: `Correct the marked ${outcome.count === 1 ? 'field' : 'fields'}, then download again.`,
      };
    case 'saved':
      return {
        intent: 'success',
        title: `${isolated(outcome.fileName)} downloaded.`,
        text: savedText(format, outcome.answers, answers),
      };
    case 'refused':
      return failed(outcome.reason, format, onRetry);
    case 'unanswered':
      return failed(
        about(
          "The app didn't respond.",
          'Your answers are still here.',
          keepsAnswers,
        ),
        format,
        onRetry,
      );
    case 'gone':
      break;
  }
  return {
    intent: 'warning',
    title: 'This template was deleted.',
    text: "The document can't be made. Copy any answers you need before you leave.",
    action: (
      <Button as="a" href={galleryAddress}>
        Back to templates
      </Button>
    ),
  };
}

interface DownloadMessageProps {
  outcome: DownloadOutcome;
  /** The kind of file that was asked for. */
  format: DocumentFormat;
  /** What the form holds now, which the message can speak of. */
  answers: Answers;
  onRetry: () => void;
  /** Closes the message of a success, which nothing else needs. */
  onDismiss: () => void;
}

export function DownloadMessage({
  onDismiss,
  ...download
}: DownloadMessageProps): ReactElement {
  const styles = useMessageStyles();
  const {intent, title, text, action} = toMessage(download);

  return (
    <MessageBar
      layout="multiline"
      intent={intent}
      politeness={intent === 'error' ? 'assertive' : 'polite'}
    >
      <MessageBarBody className={styles.body}>
        <MessageBarTitle>{title} </MessageBarTitle>
        {text}
      </MessageBarBody>
      {action !== undefined && <MessageBarActions>{action}</MessageBarActions>}
      {intent === 'success' && (
        <MessageBarActions
          containerAction={
            <Button
              appearance="transparent"
              icon={<DismissRegular />}
              aria-label="Dismiss"
              onClick={onDismiss}
            />
          }
        />
      )}
    </MessageBar>
  );
}
