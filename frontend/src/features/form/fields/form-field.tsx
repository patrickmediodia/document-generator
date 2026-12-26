/* One field of a form: its label, hint, error and control. */
import {Checkbox, Field, makeStyles} from '@fluentui/react-components';
import {memo, useState} from 'react';
import type {ReactElement} from 'react';

import {problemOf} from '../answer-checks';
import {startOf} from '../answers';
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
  /** What the field shows. */
  value: string | boolean;
  /** Told whether a date is being typed. */
  onTypingDate: (isTyping: boolean) => void;
}

function Control({
  field,
  value,
  isUnfinishedDate,
  onAnswer,
  onUnfinishedDate,
  onTypingDate,
}: ControlSwitchProps): ReactElement {
  const text = typeof value === 'string' ? value : '';
  function take(next: string | boolean) {
    onAnswer(field, next);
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
        <ComboboxControl
          value={text}
          start={field.start}
          options={field.options}
          onAnswer={take}
        />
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
          checked={value === true}
          onChange={(_event, data) => take(data.checked === true)}
        />
      );
  }
}

function LabelledControl(props: FormFieldProps): ReactElement {
  const styles = useStyles();
  const {field, answer, isUnfinishedDate} = props;
  // A date passes through wrong ones while typed, so it waits to be left.
  const [isTypingDate, setIsTypingDate] = useState(false);
  const problem = isTypingDate
    ? undefined
    : problemOf(field.type, answer, isUnfinishedDate);
  const value = answer ?? startOf(field);
  const hint = hintOf(field, value);

  return (
    <Field
      className={styles.field}
      data-field-id={field.id}
      // A checkbox has its label beside it.
      {...(field.type !== 'checkbox' && {label: field.label})}
      {...(hint !== undefined && {hint})}
      {...(problem !== undefined && {validationMessage: problem})}
    >
      <Control {...props} value={value} onTypingDate={setIsTypingDate} />
    </Field>
  );
}

/** Drawn again only when its own answer changes, for forms of 500 fields. */
export const FormField = memo(LabelledControl);
