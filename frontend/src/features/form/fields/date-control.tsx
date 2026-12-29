/* The browser's date picker in Fluent's input. */
import {Input, makeStyles} from '@fluentui/react-components';
import type {InputProps} from '@fluentui/react-components';
import type {KeyboardEvent, ReactElement} from 'react';

import type {ControlProps} from './field-control';

const useStyles = makeStyles({input: {maxWidth: '240px'}});

interface DateControlProps extends ControlProps<string | null> {
  onTyping: (isTyping: boolean) => void;
}

export function DateControl({
  value,
  onChange,
  onBlur,
  onTyping,
  ...field
}: DateControlProps & Omit<InputProps, keyof DateControlProps>): ReactElement {
  const styles = useStyles();

  function check(input: HTMLInputElement) {
    const next = input.validity.badInput ? null : input.value;
    if (value !== next) {
      onChange(next);
    }
  }

  // A partial date can change without an input event. Escape may arrive before keyup.
  function checkAtKey({currentTarget}: KeyboardEvent<HTMLInputElement>) {
    if (currentTarget.validity.badInput !== (value === null)) {
      onTyping(true);
      check(currentTarget);
    }
  }

  return (
    <Input
      {...field}
      className={styles.input}
      type="date"
      max="9999-12-31"
      autoComplete="off"
      value={value ?? ''}
      onChange={(event) => {
        onTyping(true);
        check(event.target);
      }}
      onBlur={(event) => {
        onTyping(false);
        check(event.target);
        onBlur();
      }}
      onKeyDown={checkAtKey}
      onKeyUp={checkAtKey}
    />
  );
}
