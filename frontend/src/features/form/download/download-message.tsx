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

function toMessage(outcome: Outcome, onRetry: () => void): Message {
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
        text: "Find it in your browser's downloads. Your answers are still here if you want to change something.",
      };
    case 'refused':
      return failed(outcome.reason, onRetry);
    case 'unanswered':
      return failed(
        "The app didn't respond. Your answers are still here.",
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
  onRetry: () => void;
  /** Closes the message of a success, which nothing else needs. */
  onDismiss: () => void;
}

export function DownloadMessage({
  outcome,
  onRetry,
  onDismiss,
}: DownloadMessageProps): ReactElement {
  const {intent, title, text, action} = toMessage(outcome, onRetry);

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
