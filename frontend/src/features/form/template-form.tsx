/* The form of a loaded template: its heading, sheet of fields and actions. */
import {makeStyles, tokens} from '@fluentui/react-components';
import {useCallback, useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

import type {Draft} from './answers';
import {Column} from './column';
import {FormActions} from './download/form-actions';
import {useDownload} from './download/use-download';
import {FormField} from './fields/form-field';
import {FormHeader} from './form-header';
import type {FormTemplate} from './form-template';
import type {DraftActions} from './use-drafts';

const useStyles = makeStyles({
  form: {
    flexGrow: 1,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalL,
  },
  sheet: {
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalXL,
    marginBlockEnd: tokens.spacingVerticalXXL,
    padding: tokens.spacingHorizontalXXXL,
    backgroundColor: tokens.colorNeutralBackground1,
    borderRadius: tokens.borderRadiusLarge,
    boxShadow: tokens.shadow4,
    [belowLarge]: {padding: tokens.spacingHorizontalXXL},
    [belowSmall]: {padding: tokens.spacingHorizontalL, borderRadius: 0},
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
  const [unfinishedDates, setUnfinishedDates] = useState<ReadonlySet<string>>(
    () => new Set(),
  );

  // A new number draws the fields anew, which empties half-typed dates too.
  const [clearCount, setClearCount] = useState(0);
  const download = useDownload({
    templateId,
    templateName: name,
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
    (fieldId: string, value: string | boolean) => {
      // The message is about answers that have now changed.
      dismiss();
      actions.answer(templateId, fieldId, value);
    },
    [actions, dismiss, templateId],
  );
  const noteDate = useCallback((fieldId: string, isUnfinished: boolean) => {
    setUnfinishedDates((current) => {
      if (current.has(fieldId) === isUnfinished) {
        return current;
      }
      const next = new Set(current);
      if (isUnfinished) {
        next.add(fieldId);
      } else {
        next.delete(fieldId);
      }
      return next;
    });
  }, []);

  return (
    <form
      className={styles.form}
      noValidate
      autoComplete="off"
      // Enter must not send the page away.
      onSubmit={(event) => event.preventDefault()}
    >
      <Column>
        <FormHeader name={name} />
      </Column>
      <Column fillsPhone>
        <div key={clearCount} className={styles.sheet}>
          {fields.map((field) => (
            <FormField
              key={field.id}
              field={field}
              answer={draft.answers[field.id]}
              isUnfinishedDate={unfinishedDates.has(field.id)}
              onAnswer={answer}
              onUnfinishedDate={noteDate}
            />
          ))}
        </div>
      </Column>
      <FormActions
        fields={fields}
        answers={draft.answers}
        unfinishedDates={unfinishedDates}
        download={download}
        onClear={() => {
          actions.clear(templateId);
          setUnfinishedDates(new Set());
          setClearCount((count) => count + 1);
        }}
      />
    </form>
  );
}
