/* The form of a loaded template: its heading, fields and actions. */
import {DrawerBody, makeStyles, tokens} from '@fluentui/react-components';
import {
  useCallback,
  useLayoutEffect,
  useImperativeHandle,
  useRef,
  useState,
} from 'react';
import type {ReactElement, RefObject} from 'react';

import {emptyDraft, isUnsaved, withAnswer} from './answers';
import type {Draft} from './answers';
import {CloseQuestion} from './close-question';
import type {Closing} from './close-question';
import {FormActions} from './download/form-actions';
import {useDownload} from './download/use-download';
import {FormField} from './fields/form-field';
import {useLastField} from './fields/use-last-field';
import {hasHalfDate} from './fields/has-half-date';
import {useUnfinishedDates} from './fields/use-unfinished-dates';
import {FormHeader} from './form-header';
import type {BinOutcome} from './use-restore-template';
import type {FormField as Description, FormTemplate} from './form-template';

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

/** Whether closing would lose something, looked up when it is asked. */
function lossCheck(
  formRef: RefObject<HTMLFormElement | null>,
  draft: Draft,
  {isPreparing}: {isPreparing: boolean},
) {
  // Closing also cancels a document that is being made.
  return () => isPreparing || hasHalfDate(formRef) || isUnsaved(draft);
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
  const [draft, setDraft] = useState(emptyDraft);
  const formRef = useRef<HTMLFormElement>(null);
  const unfinishedDates = useUnfinishedDates();
  const lastField = useLastField();
  const focusFrame = useRef(0);
  useLayoutEffect(() => {
    if (isAsked) cancelAnimationFrame(focusFrame.current);
  }, [isAsked]);
  // A new number draws the fields anew, which empties half-typed dates too.
  const [clearCount, setClearCount] = useState(0);
  const download = useDownload({
    templateId,
    templateName: name,
    fields,
    onSaved: (downloaded) => setDraft((last) => ({...last, downloaded})),
    restored,
  });
  const {dismissStale} = download;
  const hasAnswersToLose = unfinishedDates.ids.size > 0 || isUnsaved(draft);
  // What the app asks as it closes, which also cancels a document being made.
  useImperativeHandle(checkRef, () => lossCheck(formRef, draft, download));

  const answer = useCallback(
    (field: Description, value: string | boolean) => {
      // The message is about answers that have now changed.
      dismissStale();
      setDraft((last) => ({
        ...last,
        answers: withAnswer(last.answers, field, value),
      }));
    },
    [dismissStale, setDraft],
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
        <div key={clearCount} className={styles.fields}>
          {fields.map((field) => (
            <FormField
              key={field.id}
              field={field}
              answer={draft.answers[field.id]}
              isUnfinishedDate={unfinishedDates.ids.has(field.id)}
              onAnswer={answer}
              onUnfinishedDate={unfinishedDates.note}
            />
          ))}
        </div>
      </DrawerBody>
      <FormActions
        fields={fields}
        answers={draft.answers}
        unfinishedDates={unfinishedDates.ids}
        download={download}
        template={{
          templateId,
          name,
          onRestore: download.noteRestore,
          onDone: (outcome) => {
            setName(outcome.kind === 'restored' ? outcome.name : name);
            download.report(outcome);
          },
        }}
        isInterrupted={isAsked}
        onClear={() => {
          setDraft(emptyDraft);
          unfinishedDates.forgetAll();
          setClearCount((count) => count + 1);
        }}
      />
      <CloseQuestion
        isAsked={isAsked}
        templateName={name}
        canDownload={!download.isGone}
        isMaking={download.isPreparing}
        hasAnswers={hasAnswersToLose}
        onStay={() => {
          onStay();
          // After the question has let go of focus.
          focusFrame.current = requestAnimationFrame(() =>
            lastField.focus(fields[0]?.id),
          );
        }}
        onDiscard={() => {
          download.cancel();
          onDiscard();
        }}
      />
    </form>
  );
}
