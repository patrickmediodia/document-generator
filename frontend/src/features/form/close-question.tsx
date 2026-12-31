/* The question before a form's answers are lost. */
import {useEffect, useEffectEvent} from 'react';
import type {ReactElement, Ref} from 'react';

import {isolated} from '@/lib/isolate-name';
import {ConfirmDialog} from './confirm-dialog';

/** What the app and a form tell each other about closing it. */
export interface Closing {
  /** Something asked to close the form, which holds what would be lost. */
  isAsked: boolean;
  onStay: () => void;
  onDiscard: () => void;
  /**
   * Where the form puts its answer to whether closing would lose something,
   * which is asked at the moment of closing.
   */
  checkRef: Ref<() => boolean>;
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

function Stay({onStay}: Pick<CloseQuestionProps, 'onStay'>): null {
  const stay = useEffectEvent(onStay);
  useEffect(() => {
    stay();
  }, []);
  return null;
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
  if (isOutdated) {
    return <Stay onStay={onStay} />;
  }
  return isAsked ? (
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
