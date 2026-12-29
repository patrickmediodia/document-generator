/*
 * What can be done with a form as a whole: download it and clear it, with what
 * either asks first.
 */
import {useRef, useState} from 'react';
import type {ReactElement, RefObject} from 'react';
import {useFormState, useWatch} from 'react-hook-form';
import type {UseFormReturn} from 'react-hook-form';

import {MessageArea} from '@/components/message-area';

import {blankFields} from '../answer-checks';
import {hasAnswers} from '../answers';
import type {FormValues} from '../answers';
import type {DocumentFormat} from '../form-api';
import type {FormField} from '../form-template';
import {BlankFieldsDialog} from './blank-fields-dialog';
import {BottomBar} from './bottom-bar';
import {ConfirmDialog} from './confirm-dialog';
import {describeOutcome} from './describe-outcome';
import type {useDownload} from './use-download';

interface FormActionsProps {
  fields: readonly FormField[];
  form: UseFormReturn<FormValues>;
  download: ReturnType<typeof useDownload>;
  templateName: string;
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

interface FeedbackProps extends Pick<
  FormActionsProps,
  'download' | 'templateName'
> {
  hasAnswers: boolean;
  hasLaterChanges: boolean;
  buttonRef: RefObject<HTMLButtonElement | null>;
  retry: () => void;
}

function Feedback({
  download,
  hasAnswers: keepsAnswers,
  hasLaterChanges,
  templateName,
  buttonRef,
  retry,
}: FeedbackProps) {
  const {outcome, format} = download;
  return (
    <MessageArea
      id={download.id}
      message={
        outcome &&
        describeOutcome(outcome, {
          format,
          name: templateName,
          hasAnswers: keepsAnswers,
          hasLaterChanges,
        })
      }
      disableDismiss={download.isRestoring}
      isBusy={() => download.isRestoring}
      onDismiss={() => {
        buttonRef.current?.focus();
        download.dismiss();
      }}
      onAction={(action) => {
        if (action === 'restore') {
          download.restore();
        } else {
          buttonRef.current?.focus();
          retry();
        }
      }}
    />
  );
}

export function FormActions({
  fields,
  form: {control, getValues, handleSubmit, setFocus},
  download,
  templateName,
  isInterrupted,
  onClear,
}: FormActionsProps): ReactElement {
  // A question about blank fields keeps the kind of file that it is asked for.
  const [asked, setAsked] = useState<
    {blanksBefore: DocumentFormat; blanks: FormField[]} | 'clear'
  >();
  const {outcome, preparing, format, send, report} = download;
  const {isDirty} = useFormState({control});
  const {blankCount, changed} = useWatch({
    control,
    compute: (values) => ({
      blankCount: blankFields(fields, values).length,
      changed: hasAnswers(fields, values),
    }),
  });
  const downloadRefs = useDownloadRefs();
  const clearRef = useRef<HTMLButtonElement>(null);
  if (isInterrupted && asked !== undefined) {
    setAsked(undefined);
  }

  function start(chosen: DocumentFormat) {
    if (preparing !== undefined || download.restoreRunning()) {
      return;
    }
    void handleSubmit(
      (values) => {
        const blanks = blankFields(fields, values);
        if (blanks.length > 0) {
          setAsked({blanksBefore: chosen, blanks});
        } else {
          send(values, chosen);
        }
      },
      (errors) => report({kind: 'invalid', count: Object.keys(errors).length}),
    )();
  }

  function close() {
    setAsked(undefined);
  }

  /** Focuses a field once the dialog has let go of focus. */
  function focusAfterClosing(field: FormField | undefined) {
    close();
    requestAnimationFrame(() => {
      if (field) {
        setFocus(field.name);
      }
    });
  }

  return (
    <>
      <BottomBar
        blankCount={blankCount}
        message={
          <Feedback
            download={download}
            hasAnswers={changed}
            hasLaterChanges={isDirty}
            templateName={templateName}
            buttonRef={downloadRefs[format]}
            retry={() => start(format)}
          />
        }
        // It cannot work until the template is restored.
        isBlocked={outcome?.kind === 'binned'}
        preparing={preparing}
        onClear={changed ? () => setAsked('clear') : undefined}
        onDownload={start}
        downloadRefs={downloadRefs}
        clearRef={clearRef}
      />
      {typeof asked === 'object' && (
        <BlankFieldsDialog
          fields={asked.blanks}
          onKeepEditing={() => focusAfterClosing(asked.blanks[0])}
          onDownload={() => {
            close();
            send(getValues(), asked.blanksBefore);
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
            download.dismissStale();
            onClear();
            focusAfterClosing(fields[0]);
          }}
        />
      )}
    </>
  );
}
