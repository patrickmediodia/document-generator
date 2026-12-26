/*
 * What can be done with a form as a whole: download it and clear it, with what
 * either asks first.
 */
import {useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {blankFields, problemOf} from '../answer-checks';
import {hasAnswers} from '../answers';
import type {Answers} from '../answers';
import {focusField} from '../fields/focus-field';
import type {FormField} from '../form-template';
import {BlankFieldsDialog} from './blank-fields-dialog';
import {BottomBar} from './bottom-bar';
import {ConfirmDialog} from './confirm-dialog';
import {DownloadMessage} from './download-message';
import type {FormTemplateRef} from './recycle-bin-message';
import {isBinOutcome, useBinViews} from '../bin-views';
import type {useDownload} from './use-download';

interface LatestMessageProps {
  download: ReturnType<typeof useDownload>;
  template: FormTemplateRef;
  keepsAnswers: boolean;
  onRetry: () => void;
  onDismiss: () => void;
}

/** How the last download or restore went, if there is something to say. */
function LatestMessage({
  download: {result},
  onRetry,
  template,
  ...message
}: LatestMessageProps) {
  const {Message} = useBinViews();
  if (!result) {
    return null;
  }
  const {id, outcome} = result;
  // A new element for every result, so that each one is announced.
  return isBinOutcome(outcome) ? (
    <Message key={id} outcome={outcome} template={template} {...message} />
  ) : (
    <DownloadMessage
      key={id}
      outcome={outcome}
      onRetry={onRetry}
      {...message}
    />
  );
}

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

export function FormActions({
  fields,
  answers,
  unfinishedDates,
  download,
  template,
  isInterrupted,
  onClear,
}: FormActionsProps): ReactElement {
  const [asked, setAsked] = useState<'blank' | 'clear'>();
  const {result, isPreparing, send, report, dismiss} = download;
  const blanks = blankFields(fields, answers);
  const downloadRef = useRef<HTMLButtonElement>(null);
  if (isInterrupted && asked !== undefined) {
    setAsked(undefined);
  }

  function start() {
    if (isPreparing) {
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
      setAsked('blank');
    } else {
      send(answers);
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
            keepsAnswers={hasAnswers(answers)}
            onRetry={start}
            onDismiss={() => {
              // This message goes away, so focus cannot stay in it.
              downloadRef.current?.focus();
              dismiss();
            }}
          />
        }
        // It cannot work until the template is restored.
        isBlocked={result?.outcome.kind === 'binned'}
        isPreparing={isPreparing}
        onClear={hasAnswers(answers) ? () => setAsked('clear') : undefined}
        onDownload={start}
        downloadRef={downloadRef}
      />
      {asked === 'blank' && (
        <BlankFieldsDialog
          fields={blanks}
          onKeepEditing={() => focusAfterClosing(blanks[0])}
          onDownload={() => {
            close();
            send(answers);
          }}
          onDismiss={close}
        />
      )}
      {asked === 'clear' && (
        <ConfirmDialog
          title="Clear all answers?"
          stayLabel="Cancel"
          goOnLabel="Clear"
          onStay={close}
          onGoOn={() => {
            dismiss();
            onClear();
            focusAfterClosing(fields[0]);
          }}
          onDismiss={close}
        >
          {"You can't undo this. The template isn't affected."}
        </ConfirmDialog>
      )}
    </>
  );
}
