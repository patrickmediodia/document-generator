/* The question before a form's answers are lost. */
import {useEffect, useEffectEvent} from 'react';
import type {ReactElement} from 'react';

import {isolated} from '@/lib/isolate-name';
import {ConfirmDialog} from './download/confirm-dialog';

/** What the app and a form tell each other about closing it. */
export interface Closing {
  /** Something asked to close the form, which holds what would be lost. */
  isAsked: boolean;
  onStay: () => void;
  onDiscard: () => void;
  /**
   * Takes the form's answer to whether closing would lose something, which is
   * asked at the moment of closing. A form that goes takes it back.
   */
  keepCheck: (hasSomethingToLose: (() => boolean) | undefined) => void;
}

interface CloseQuestionProps {
  /** Something asked to close the form. */
  isAsked: boolean;
  templateName: string;
  /** False when the template is deleted, so no document can be made. */
  canDownload: boolean;
  /** Whether a document is being made, which closing stops. */
  isMaking: boolean;
  /** Whether there are answers to lose. */
  hasAnswers: boolean;
  onStay: () => void;
  onDiscard: () => void;
}

/** What closing would lose. */
function warningOf({
  templateName,
  canDownload,
  isMaking,
  hasAnswers,
}: Pick<
  CloseQuestionProps,
  'templateName' | 'canDownload' | 'isMaking' | 'hasAnswers'
>) {
  const answers = `answers in "${isolated(templateName)}" will be lost.`;
  if (isMaking) {
    const stops = 'Your document is still being made. Closing stops it';
    return hasAnswers ? `${stops}, and your ${answers}` : `${stops}.`;
  }
  const lost = `Your ${answers}`;
  return canDownload
    ? `${lost} Download the document first to keep them.`
    : lost;
}

/**
 * Asks for as long as closing would lose something. When a download ends and
 * leaves nothing to lose, the form stays.
 */
export function CloseQuestion({
  isAsked,
  onStay,
  onDiscard,
  ...facts
}: CloseQuestionProps): ReactElement | null {
  const isOutdated = isAsked && !facts.isMaking && !facts.hasAnswers;
  const drop = useEffectEvent(onStay);

  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- a download ends, not an event of the question's, and the answer follows from what is left
    if (isOutdated) {
      drop();
    }
  }, [isOutdated]);

  return isAsked && !isOutdated ? (
    <ConfirmDialog
      title="Close without saving?"
      stayLabel="Keep editing"
      // With no answers to lose, only the file being made would be.
      goOnLabel={
        facts.isMaking && !facts.hasAnswers
          ? 'Stop and close'
          : 'Discard answers'
      }
      isStayMain
      onStay={onStay}
      onGoOn={onDiscard}
      onDismiss={onStay}
    >
      {warningOf(facts)}
    </ConfirmDialog>
  ) : null;
}
