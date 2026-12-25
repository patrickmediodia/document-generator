/* A text box that starts at one line and grows with its text. */
import {makeStyles, Textarea} from '@fluentui/react-components';
import type {TextareaProps} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {ControlProps} from './field-control';

const useStyles = makeStyles({
  textarea: {
    fieldSizing: 'content',
    height: 'auto',
    minHeight: '32px',
    maxHeight: '240px',
  },
});

export function TextControl({
  value,
  onAnswer,
  ...field
}: ControlProps<string> & TextareaProps): ReactElement {
  const styles = useStyles();

  return (
    <Textarea
      {...field}
      rows={1}
      autoComplete="off"
      textarea={{className: styles.textarea}}
      value={value}
      onChange={(_event, data) => onAnswer(data.value)}
    />
  );
}
