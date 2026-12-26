/*
 * What can be done with a form as a whole: download it and clear it, with what
 * either asks first.
 */
import {useRef, useState} from 'react';
import type {ReactElement, RefObject} from 'react';

import {blankFields, problemOf} from '../answer-checks';
import {hasAnswers} from '../answers';
import type {Answers} from '../answers';
import type {DocumentFormat} from '../form-api';
import {focusField} from '../fields/focus-field';
import type {FormField} from '../form-template';
import {BlankFieldsDialog} from './blank-fields-dialog';
import {BottomBar} from './bottom-bar';
import {ConfirmDialog} from './confirm-dialog';
import {DownloadMessage} from './download-message';
import type {FormTemplateRef} from './recycle-bin-message';
import {isBinOutcome, useBinViews} from '../bin-views';
import type {useDownload} from './use-download';

interface FormActionsProps {
  fields: readonly FormField[];
  answers: Answers;
  unfinishedDates: ReadonlySet<string>;
  download: ReturnType<typeof useDownload>;
  template: FormTemplateRef;
  /** A question about the whole form has come up, which ends this one's. */
  isInterrupted: boolean;
  onClear: () => void;
}

/** The download buttons, where focus goes back to. */
function useDownloadRefs() {
  const wordRef = useRef<HTMLButtonElement>(null);
  const pdfRef = useRef<HTMLButtonElement>(null);
  return {word: wordRef, pdf: pdfRef};
}

/** Focuses a button once a dialog has let go of focus. */
function focusLater(ref: RefObject<HTMLButtonElement | null>) {
  requestAnimationFrame(() => ref.current?.focus());
}

interface ClearQuestionProps {
  /** The button that asked. */
  buttonRef: RefObject<HTMLButtonElement | null>;
  onClose: () => void;
  onClear: () => void;
}

function ClearQuestion({buttonRef, onClose, onClear}: ClearQuestionProps) {
  return (
    <ConfirmDialog
      title="Clear all answers?"
      stayLabel="Cancel"
      goOnLabel="Clear"
      onStay={() => {
        onClose();
        // As for the download.
        focusLater(buttonRef);
      }}
      onGoOn={onClear}
      onDismiss={onClose}
    >
      {
        "Fields go back to what the template has, or to empty. You can't undo this."
      }
    </ConfirmDialog>
  );
}

interface LatestMessageProps {
  download: ReturnType<typeof useDownload>;
  template: FormTemplateRef;
  answers: Answers;
  buttonRefs: ReturnType<typeof useDownloadRefs>;
  onRetry: () => void;
}

/** How the last download or restore went, if there is something to say. */
function LatestMessage({
  download: {result, format, dismiss},
  template,
  answers,
  buttonRefs,
  onRetry,
}: LatestMessageProps) {
  const {Message} = useBinViews();

  /** The message goes away, so focus cannot stay in it. */
  function leave(next: () => void) {
    buttonRefs[format].current?.focus();
    next();
  }

  if (!result) {
    return null;
  }
  const {id, outcome} = result;
  // A new element for every result, so that each one is announced.
  return isBinOutcome(outcome) ? (
    <Message
      key={id}
      outcome={outcome}
      template={template}
      keepsAnswers={hasAnswers(answers)}
      onDismiss={() => leave(dismiss)}
    />
  ) : (
    <DownloadMessage
      key={id}
      outcome={outcome}
      format={format}
      answers={answers}
      onRetry={() => leave(onRetry)}
      onDismiss={() => leave(dismiss)}
    />
  );
}

export function FormActions({
  fields,
  answers,
  unfinishedDates,
  download,
  template,
  isInterrupted,
  onClear,
}: FormActionsProps): ReactElement {
  // A question about blank fields keeps the kind of file that it is asked for.
  const [asked, setAsked] = useState<
    {blanksBefore: DocumentFormat} | 'clear'
  >();
  const {result, preparing, format, send, report} = download;
  const blanks = blankFields(fields, answers);
  const downloadRefs = useDownloadRefs();
  const clearRef = useRef<HTMLButtonElement>(null);
  if (isInterrupted && asked !== undefined) {
    setAsked(undefined);
  }

  function start(chosen: DocumentFormat) {
    if (preparing !== undefined) {
      return;
    }
    const wrong = fields.filter(
      ({id, type}) =>
        problemOf(type, answers[id], unfinishedDates.has(id)) !== undefined,
    );
    const [first] = wrong;
    if (first) {
      report({kind: 'invalid', count: wrong.length});
      focusField(first.id);
    } else if (blanks.length > 0) {
      setAsked({blanksBefore: chosen});
    } else {
      send(answers, chosen);
    }
  }

  function close() {
    setAsked(undefined);
  }

  /** Focuses a field once the dialog has let go of focus. */
  function focusAfterClosing(field: FormField | undefined) {
    close();
    requestAnimationFrame(() => {
      if (field) {
        focusField(field.id);
      }
    });
  }

  return (
    <>
      <BottomBar
        blankCount={blanks.length}
        message={
          <LatestMessage
            download={download}
            template={template}
            answers={answers}
            buttonRefs={downloadRefs}
            onRetry={() => start(format)}
          />
        }
        // It cannot work until the template is restored.
        isBlocked={result?.outcome.kind === 'binned'}
        preparing={preparing}
        onClear={hasAnswers(answers) ? () => setAsked('clear') : undefined}
        onDownload={start}
        downloadRefs={downloadRefs}
        clearRef={clearRef}
      />
      {typeof asked === 'object' && (
        <BlankFieldsDialog
          fields={blanks}
          onKeepEditing={() => focusAfterClosing(blanks[0])}
          onDownload={() => {
            close();
            send(answers, asked.blanksBefore);
            // Fluent does not do this after a mouse click in Firefox.
            focusLater(downloadRefs[asked.blanksBefore]);
          }}
          onDismiss={close}
        />
      )}
      {asked === 'clear' && (
        <ClearQuestion
          buttonRef={clearRef}
          onClose={close}
          onClear={() => {
            // A running restore's message stays, to hear its answer.
            download.dismissStale();
            onClear();
            focusAfterClosing(fields[0]);
          }}
        />
      )}
    </>
  );
}
