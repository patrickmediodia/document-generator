/* One field of a form: its label, hint, error and control. */
import {Checkbox, Field, makeStyles} from '@fluentui/react-components';
import {memo, useState} from 'react';
import type {ReactElement} from 'react';

import {problemOf} from '../answer-checks';
import type {FormField as Description} from '../form-template';
import {ComboboxControl} from './combobox-control';
import {DateControl} from './date-control';
import {DropdownControl} from './dropdown-control';
import {hintOf} from './hint-of';
import {TextControl} from './text-control';

const useStyles = makeStyles({
  // A label or option without spaces wraps too.
  field: {minWidth: 0, overflowWrap: 'anywhere'},
});

interface FormFieldProps {
  field: Description;
  answer: string | boolean | undefined;
  isUnfinishedDate: boolean;
  onAnswer: (field: Description, value: string | boolean) => void;
  onUnfinishedDate: (fieldId: string, isUnfinished: boolean) => void;
}

interface ControlSwitchProps extends FormFieldProps {
  /** Told whether a date is being typed. */
  onTypingDate: (isTyping: boolean) => void;
}

function Control({
  field,
  answer,
  isUnfinishedDate,
  onAnswer,
  onUnfinishedDate,
  onTypingDate,
}: ControlSwitchProps): ReactElement {
  const text = typeof answer === 'string' ? answer : '';
  function take(value: string | boolean) {
    onAnswer(field, value);
  }

  switch (field.type) {
    case 'text':
      return <TextControl value={text} onAnswer={take} />;
    case 'date':
      return (
        <DateControl
          value={text}
          isUnfinished={isUnfinishedDate}
          onAnswer={take}
          onTyping={onTypingDate}
          onUnfinished={(isUnfinished) =>
            onUnfinishedDate(field.id, isUnfinished)
          }
        />
      );
    case 'choice':
      return field.allowsOther ? (
        <ComboboxControl value={text} options={field.options} onAnswer={take} />
      ) : (
        <DropdownControl
          value={text}
          label={field.label}
          options={field.options}
          onAnswer={take}
        />
      );
    case 'checkbox':
      return (
        <Checkbox
          label={field.label}
          checked={(answer ?? field.checked) === true}
          onChange={(_event, data) => take(data.checked === true)}
        />
      );
  }
}

function LabelledControl(props: FormFieldProps): ReactElement {
  const styles = useStyles();
  const {field, answer, isUnfinishedDate} = props;
  // A year passes through smaller ones while typed, so it waits until then.
  const [isTypingDate, setIsTypingDate] = useState(false);
  const problem = problemOf(
    field.type,
    isTypingDate ? undefined : answer,
    isUnfinishedDate,
  );
  const hint = hintOf(field, answer);

  return (
    <Field
      className={styles.field}
      data-field-id={field.id}
      // A checkbox has its label beside it.
      {...(field.type !== 'checkbox' && {label: field.label})}
      {...(hint !== undefined && {hint})}
      {...(problem !== undefined && {validationMessage: problem})}
    >
      <Control {...props} onTypingDate={setIsTypingDate} />
    </Field>
  );
}

/** Drawn again only when its own answer changes, for forms of 500 fields. */
export const FormField = memo(LabelledControl);
