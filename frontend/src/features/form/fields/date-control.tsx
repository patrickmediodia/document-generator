/* The browser's date picker in Fluent's input. */
import {Input, makeStyles} from '@fluentui/react-components';
import type {InputProps} from '@fluentui/react-components';
import type {KeyboardEvent, ReactElement} from 'react';

import type {ControlProps} from './field-control';

const useStyles = makeStyles({input: {maxWidth: '240px'}});

interface DateControlProps extends ControlProps<string> {
  isUnfinished: boolean;
  /** Told when typing starts, and when the field is left. */
  onTyping: (isTyping: boolean) => void;
  /** Told whether only part of a date is filled in. */
  onUnfinished: (isUnfinished: boolean) => void;
}

export function DateControl({
  value,
  isUnfinished,
  onAnswer,
  onUnfinished,
  onTyping,
  ...field
}: DateControlProps & Omit<InputProps, keyof DateControlProps>): ReactElement {
  const styles = useStyles();

  function check(input: HTMLInputElement) {
    onUnfinished(input.validity.badInput);
  }

  // Typing or emptying a part of a date that has no value yet changes nothing
  // else. On key down too: Escape can come while a digit's key is still held.
  function checkAtKey(event: KeyboardEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    if (!isUnfinished && input.validity.badInput) {
      onTyping(true);
      check(input);
    } else if (isUnfinished) {
      check(input);
    }
  }

  return (
    <Input
      {...field}
      className={styles.input}
      type="date"
      // The API takes years of four digits.
      max="9999-12-31"
      autoComplete="off"
      value={value}
      onChange={(event, data) => {
        onAnswer(data.value);
        onTyping(true);
        check(event.target);
      }}
      onBlur={(event) => {
        onTyping(false);
        check(event.target);
      }}
      onKeyDown={checkAtKey}
      onKeyUp={checkAtKey}
    />
  );
}
