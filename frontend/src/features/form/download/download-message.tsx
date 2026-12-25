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

import {galleryAddress} from '@/lib/addresses';

import type {DocumentFormat} from '../form-api';
import type {Outcome} from './use-download';

interface Message {
  intent: 'success' | 'warning' | 'error';
  title: string;
  text: string;
  action?: ReactNode;
}

function failed(text: string, onRetry: () => void): Message {
  return {
    intent: 'error',
    title: "Couldn't make the document.",
    text,
    action: <Button onClick={onRetry}>Try again</Button>,
  };
}

/** The text, with what is said about the answers if the form holds any. */
function about(text: string, answers: string, keepsAnswers: boolean): string {
  return keepsAnswers ? `${text} ${answers}` : text;
}

const savedTexts: Record<DocumentFormat, (keepsAnswers: boolean) => string> = {
  word: (keepsAnswers) =>
    about(
      "Find it in your browser's downloads.",
      'Your answers are still here if you want to change something.',
      keepsAnswers,
    ),
  pdf: () => 'Lines and pages can differ slightly from Word.',
};

function toMessage({
  outcome,
  format,
  keepsAnswers,
  onRetry,
}: Omit<DownloadMessageProps, 'onDismiss'>): Message {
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
        title: `${outcome.fileName} downloaded.`,
        text: savedTexts[format](keepsAnswers),
      };
    case 'refused':
      return failed(outcome.reason, onRetry);
    case 'unanswered':
      return failed(
        about(
          "The app didn't respond.",
          'Your answers are still here.',
          keepsAnswers,
        ),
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
  outcome: Outcome;
  /** The kind of file that was asked for. */
  format: DocumentFormat;
  /** Whether the form holds answers, which the message can speak of. */
  keepsAnswers: boolean;
  onRetry: () => void;
  /** Closes the message of a success, which nothing else needs. */
  onDismiss: () => void;
}

export function DownloadMessage({
  onDismiss,
  ...download
}: DownloadMessageProps): ReactElement {
  const {intent, title, text, action} = toMessage(download);

  return (
    <MessageBar
      layout="multiline"
      intent={intent}
      politeness={intent === 'error' ? 'assertive' : 'polite'}
    >
      <MessageBarBody>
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
