/* The form of a loaded template: its heading, fields and actions. */
import {DrawerBody, makeStyles, tokens} from '@fluentui/react-components';
import {useCallback, useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import type {Draft} from './answers';
import {FormActions} from './download/form-actions';
import {useDownload} from './download/use-download';
import {FormField} from './fields/form-field';
import {useUnfinishedDates} from './fields/use-unfinished-dates';
import {FormHeader} from './form-header';
import type {FormField as Description, FormTemplate} from './form-template';
import type {DraftActions} from './use-drafts';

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
  draft: Draft;
  actions: DraftActions;
}

export function TemplateForm({
  templateId,
  template: {name, fields},
  draft,
  actions,
}: TemplateFormProps): ReactElement {
  const styles = useStyles();
  const unfinishedDates = useUnfinishedDates();
  // A new number draws the fields anew, which empties half-typed dates too.
  const [clearCount, setClearCount] = useState(0);
  const download = useDownload({
    templateId,
    templateName: name,
    fields,
    onSaved: (answers) => actions.markDownloaded(templateId, answers),
  });
  const {dismiss, isGone} = download;

  // A deleted template cannot be opened again, so its answers go on leaving.
  useEffect(() => {
    if (!isGone) {
      return undefined;
    }
    return () => actions.discard(templateId);
  }, [isGone, actions, templateId]);

  const answer = useCallback(
    (field: Description, value: string | boolean) => {
      // The message is about answers that have now changed.
      dismiss();
      actions.answer(templateId, field, value);
    },
    [actions, dismiss, templateId],
  );

  return (
    <form
      className={styles.form}
      noValidate
      autoComplete="off"
      // Enter must not send the page away.
      onSubmit={(event) => event.preventDefault()}
    >
      <FormHeader name={name} />
      <DrawerBody className={styles.body}>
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
        onClear={() => {
          actions.clear(templateId);
          unfinishedDates.forgetAll();
          setClearCount((count) => count + 1);
        }}
      />
    </form>
  );
}
