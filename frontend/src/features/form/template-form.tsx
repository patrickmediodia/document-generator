/* The form of a loaded template: its heading, fields and actions. */
import {DrawerBody, makeStyles, tokens} from '@fluentui/react-components';
import {useImperativeHandle, useInsertionEffect, useRef, useState} from 'react';
import type {ReactElement, RefObject} from 'react';
import {useForm} from 'react-hook-form';

import {forgetAnswers, keepLastAnswersCheck} from '@/lib/answers-at-risk';
import {isUnsaved, startValues} from './answers';
import type {FormValues} from './answers';
import {CloseQuestion} from './close-question';
import type {Closing} from './close-question';
import {FormActions} from './download/form-actions';
import {useDownload} from './download/use-download';
import {FormField} from './fields/form-field';
import {useLastField} from './fields/use-last-field';
import {FormHeader} from './form-header';
import type {BinOutcome} from './use-restore-template';
import type {FormTemplate} from './form-template';

const useStyles = makeStyles({
  // Lets the header, the body and the footer be the drawer's own.
  form: {display: 'contents'},
  body: {
    // Room for a field and its label, however long the name or the message.
    minHeight: '10rem',
    // A field that takes focus is shown whole, not only as far as its caret.
    scrollPaddingBlock: tokens.spacingVerticalXL,
    // In a low window the drawer alone scrolls, not its body too.
    '@media (max-height: 479px)': {
      flexGrow: 0,
      flexShrink: 0,
      // As tall as its fields.
      minHeight: 'auto',
      overflow: 'visible',
    },
  },
  fields: {
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalXL,
    paddingBlock: tokens.spacingVerticalS,
  },
});

interface TemplateFormProps {
  templateId: string;
  template: FormTemplate;
  closing: Closing;
  /** What the restore that brought this form has to say. */
  restored: BinOutcome | undefined;
}

/** Answers Close's question, and keeps the answers' check while it lives. */
function useCloseCheck(
  checkRef: Closing['checkRef'],
  isAtRisk: () => boolean,
): void {
  // React cleans up no insertion effect when it only hides the form.
  useInsertionEffect(() => forgetAnswers, []);
  useImperativeHandle(checkRef, () => {
    keepLastAnswersCheck(isAtRisk);
    return isAtRisk;
  });
}

/** A date box can hold part of a date before the form knows about it. */
function hasHalfDate(formRef: RefObject<HTMLFormElement | null>): boolean {
  return [...(formRef.current?.elements ?? [])].some(
    (element) =>
      element instanceof HTMLInputElement && element.validity.badInput,
  );
}

export function TemplateForm({
  templateId,
  template: {name: loadedName, fields},
  closing: {isAsked, onStay, onDiscard, checkRef},
  restored,
}: TemplateFormProps): ReactElement {
  const styles = useStyles();
  // Restoring can give the template a number behind its name.
  const [name, setName] = useState(loadedName);
  const form = useForm<FormValues>({
    defaultValues: startValues(fields),
    mode: 'all',
  });
  const {
    control,
    getValues,
    setFocus,
    formState: {defaultValues, isSubmitting},
  } = form;
  const formRef = useRef<HTMLFormElement>(null);
  const lastField = useLastField(isAsked);
  // A new number draws the fields anew, which empties half-typed dates too.
  const [clearCount, setClearCount] = useState(0);
  const download = useDownload({
    templateId,
    templateName: name,
    onRenamed: setName,
    fields,
    onSaved: form.resetDefaultValues,
    getValues,
    restored,
  });
  function unsaved() {
    return isUnsaved(fields, getValues(), defaultValues);
  }
  // Close can run before isSubmitting renders or Query sees the request.
  const checkingDownloadRef = useRef(false);
  useCloseCheck(
    checkRef,
    () =>
      checkingDownloadRef.current ||
      download.isPreparingNow() ||
      hasHalfDate(formRef) ||
      unsaved(),
  );

  return (
    <form
      ref={formRef}
      className={styles.form}
      noValidate
      autoComplete="off"
      // Enter must not send the page away.
      onSubmit={(event) => event.preventDefault()}
    >
      <FormHeader name={name} />
      <DrawerBody
        className={styles.body}
        onFocus={(event) => lastField.note(event.target)}
      >
        <div key={clearCount} className={styles.fields} inert={isAsked}>
          {fields.map((field) => (
            <FormField
              key={field.id}
              field={field}
              control={control}
              dismissStale={download.dismissStale}
            />
          ))}
        </div>
      </DrawerBody>
      <FormActions
        fields={fields}
        form={form}
        download={download}
        checkingDownloadRef={checkingDownloadRef}
        templateName={name}
        isInterrupted={isAsked}
        onClear={() => {
          form.reset(startValues(fields));
          setClearCount((count) => count + 1);
        }}
      />
      <CloseQuestion
        isAsked={isAsked}
        templateName={name}
        canDownload={!download.isGone}
        isMaking={isSubmitting || download.isPreparing}
        hasAnswers={isAsked && unsaved()}
        onStay={() => {
          onStay();
          lastField.focus(() => {
            if (fields[0]) {
              setFocus(fields[0].name);
            }
          });
        }}
        onDiscard={() => {
          download.cancel();
          onDiscard();
        }}
      />
    </form>
  );
}
