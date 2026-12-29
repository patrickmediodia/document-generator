/* One field of a form: its label, hint, error and control. */
import {Checkbox, Field, makeStyles} from '@fluentui/react-components';
import {memo, useMemo, useState} from 'react';
import type {ReactElement} from 'react';
import {useController} from 'react-hook-form';
import type {Control} from 'react-hook-form';

import {problemOf} from '../answer-checks';
import type {FormValues, Value} from '../answers';
import type {ControlProps} from './field-control';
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
  control: Control<FormValues>;
  dismissStale: () => void;
}

interface FieldInputProps extends ControlProps<Value> {
  field: Description;
  onTypingDate: (isTyping: boolean) => void;
}

function FieldInput({
  field,
  value,
  onTypingDate,
  onChange,
  ...props
}: FieldInputProps): ReactElement {
  const text = typeof value === 'string' ? value : '';
  switch (field.type) {
    case 'text':
      return <TextControl {...props} onChange={onChange} value={text} />;
    case 'date':
      return (
        <DateControl
          {...props}
          onChange={onChange}
          value={value === null ? null : text}
          onTyping={onTypingDate}
        />
      );
    case 'choice':
      return field.allowsOther ? (
        <ComboboxControl
          {...props}
          onChange={onChange}
          value={text}
          start={field.start}
          options={field.options}
        />
      ) : (
        <DropdownControl
          {...props}
          onChange={onChange}
          value={text}
          label={field.label}
          options={field.options}
        />
      );
    case 'checkbox':
      return (
        <Checkbox
          {...props}
          label={field.label}
          checked={value === true}
          onChange={(_event, data) => onChange(data.checked === true)}
        />
      );
  }
}

function LabelledControl({
  field,
  control,
  dismissStale,
}: FormFieldProps): ReactElement {
  const styles = useStyles();
  const {field: input, fieldState} = useController({
    name: field.name,
    control,
    rules: {validate: (answer) => problemOf(field, answer)},
  });
  const [isTypingDate, setIsTypingDate] = useState(false);
  const problem = isTypingDate ? undefined : fieldState.error?.message;
  // Submit notifies every field, even those whose error stayed the same.
  return useMemo(() => {
    const {value, ref, onChange, onBlur} = input;
    const hint = hintOf(field, value);
    return (
      <Field
        className={styles.field}
        {...(field.type !== 'checkbox' && {label: field.label})}
        {...(hint !== undefined && {hint})}
        {...(problem !== undefined && {validationMessage: problem})}
      >
        <FieldInput
          field={field}
          value={value}
          ref={ref}
          onBlur={onBlur}
          onChange={(next) => {
            dismissStale();
            onChange(next);
          }}
          onTypingDate={setIsTypingDate}
        />
      </Field>
    );
  }, [input, field, dismissStale, problem, styles.field]);
}

export const FormField = memo(LabelledControl);
