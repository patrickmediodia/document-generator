/* Says that the form's template is in the recycle bin, or has left it. */
import {
  Button,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  MessageBarTitle,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {useEffect, useRef} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {isolated} from '@/lib/isolate-name';
import {useMessageStyles} from '@/components/message-styles';
import {AppButton} from '@/components/app-links';
import {backWords, deletedForGoodWords} from '@/lib/template-words';
import type {TemplateName} from '@/api/types.gen';

import {useRestoreTemplate} from '../use-restore-template';
import type {BinOutcome} from '../use-restore-template';

/** The form's template, and what takes the news of a restore. */
export interface FormTemplateRef {
  templateId: string;
  name: string;
  onRestore: () => void;
  onDone: (outcome: BinOutcome) => void;
}

interface Restoring {
  name: string;
  isRestoring: boolean;
  restore: (oldName: string) => void;
}

interface Message {
  intent: 'success' | 'warning' | 'error';
  title: string;
  text: string;
  actions?: ReactNode;
}

/** The template that has the name now is offered first. */
function binnedActions(
  sameName: TemplateName | undefined,
  {name, isRestoring, restore}: Restoring,
) {
  return (
    <>
      {sameName && (
        <AppButton
          appearance="primary"
          to="/templates/$templateId"
          params={{templateId: sameName.id}}
        >
          Open current
        </AppButton>
      )}
      <Button
        appearance={sameName ? 'secondary' : 'primary'}
        disabledFocusable={isRestoring}
        onClick={() => restore(name)}
      >
        {sameName ? 'Restore old' : 'Restore template'}
      </Button>
    </>
  );
}

function binned(
  sameName: TemplateName | undefined,
  restoring: Restoring,
  keepsAnswers: boolean,
): Message {
  const why = sameName
    ? `Another template is called "${isolated(sameName.name)}" now, and may have replaced this one.`
    : "The document can't be made.";
  return {
    intent: 'warning',
    title: 'This template is in the recycle bin.',
    text: keepsAnswers ? `${why} Your answers are still here.` : why,
    actions: binnedActions(sameName, restoring),
  };
}

function restored(oldName: string, name: string): Message {
  const {title, text} = backWords(oldName, name);
  const next = 'You can download your document now.';
  return {
    intent: 'success',
    title,
    text: text === undefined ? next : `${text} ${next}`,
  };
}

function restoreFailed(
  reason: string | undefined,
  {name, isRestoring, restore}: Restoring,
): Message {
  return {
    intent: 'error',
    title: "Couldn't restore the template.",
    text: reason ?? "The app didn't respond.",
    actions: (
      <Button disabledFocusable={isRestoring} onClick={() => restore(name)}>
        Try again
      </Button>
    ),
  };
}

function toMessage(
  outcome: BinOutcome,
  restoring: Restoring,
  keepsAnswers: boolean,
): Message {
  switch (outcome.kind) {
    case 'binned':
      return binned(outcome.sameName, restoring, keepsAnswers);
    case 'restored':
      return restored(outcome.oldName, outcome.name);
    case 'restoreFailed':
      return restoreFailed(outcome.reason, restoring);
    case 'purged':
      break;
  }
  return {intent: 'warning', ...deletedForGoodWords(restoring.name)};
}

interface RecycleBinMessageProps {
  outcome: BinOutcome;
  template: FormTemplateRef;
  keepsAnswers: boolean;
  onDismiss: () => void;
}

export function RecycleBinMessage({
  outcome,
  template: {templateId, name, onRestore, onDone},
  keepsAnswers,
  onDismiss,
}: RecycleBinMessageProps): ReactElement {
  const styles = useMessageStyles();
  const barRef = useRef<HTMLDivElement>(null);
  const restoring = useRestoreTemplate(templateId, (next) => {
    // Whether the person is still here, and not on to something else.
    const {activeElement, body} = document;
    const takesFocus =
      activeElement === body ||
      barRef.current?.contains(activeElement) === true;
    onDone({...next, takesFocus});
  });
  const {intent, title, text, actions} = toMessage(
    outcome,
    {
      name,
      isRestoring: restoring.isRestoring,
      restore(oldName) {
        onRestore();
        restoring.restore(oldName);
      },
    },
    keepsAnswers,
  );
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const ref = useMergedRefs(barRef);

  // What follows a restore takes focus from the button that asked for it. By
  // now that button is gone, and the drawer has given focus to another one.
  const {takesFocus} = outcome;
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- only the message that a restore leads to can take focus, once it is drawn
    if (takesFocus !== true) {
      return;
    }
    const {activeElement, body} = document;
    if (activeElement === body || activeElement instanceof HTMLButtonElement) {
      barRef.current?.focus();
    }
  }, [takesFocus]);

  return (
    <MessageBar
      ref={ref}
      tabIndex={-1}
      layout="multiline"
      intent={intent}
      politeness={intent === 'error' ? 'assertive' : 'polite'}
    >
      <MessageBarBody className={styles.body}>
        <MessageBarTitle>{title} </MessageBarTitle>
        {text}
      </MessageBarBody>
      {/* Its own, ahead of "Dismiss", so that Tab reaches these first. */}
      <MessageBarActions>{actions}</MessageBarActions>
      <MessageBarActions
        containerAction={
          <Button
            appearance="transparent"
            icon={<DismissRegular />}
            aria-label="Dismiss"
            // The answer to a restore is heard only while this message stays.
            disabledFocusable={restoring.isRestoring}
            onClick={onDismiss}
          />
        }
      />
    </MessageBar>
  );
}
