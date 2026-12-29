/* A text box that starts at one line and grows with its text. */
import {makeStyles, Textarea, tokens} from '@fluentui/react-components';
import type {TextareaProps} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {ControlProps} from './field-control';

const useStyles = makeStyles({
  textarea: {
    fieldSizing: 'content',
    // The box grows with its text, but never wider than its column.
    width: '100%',
    minWidth: 0,
    overflowWrap: 'anywhere',
    height: 'auto',
    // One line makes a box as high as the other controls.
    minHeight: '28px',
    paddingBlock: tokens.spacingVerticalXS,
    maxHeight: '240px',
  },
});

export function TextControl({
  value,
  onChange,
  ...field
}: ControlProps<string> &
  Omit<TextareaProps, keyof ControlProps<string>>): ReactElement {
  const styles = useStyles();

  return (
    <Textarea
      {...field}
      rows={1}
      autoComplete="off"
      textarea={{className: styles.textarea}}
      value={value}
      onChange={(_event, data) => onChange(data.value)}
    />
  );
}
