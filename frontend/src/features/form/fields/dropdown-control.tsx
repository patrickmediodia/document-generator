/* A list to choose one option from. */
import {Dropdown, makeStyles, Option} from '@fluentui/react-components';
import type {DropdownProps} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {ControlProps} from './field-control';
import {keyed} from './option-list';

const useStyles = makeStyles({dropdown: {minWidth: 0}});

interface DropdownControlProps extends ControlProps<string> {
  label: string;
  options: readonly string[];
}

export function DropdownControl({
  value,
  label,
  options,
  onAnswer,
  ...field
}: DropdownControlProps &
  Omit<DropdownProps, keyof DropdownControlProps>): ReactElement {
  const styles = useStyles();

  return (
    <Dropdown
      {...field}
      className={styles.dropdown}
      clearable
      clearButton={{'aria-label': `Clear ${label}`}}
      placeholder="Choose an option"
      value={value}
      selectedOptions={value === '' ? [] : [value]}
      onOptionSelect={(_event, data) => onAnswer(data.optionValue ?? '')}
    >
      {keyed(options).map(({key, option}) => (
        <Option key={key}>{option}</Option>
      ))}
    </Dropdown>
  );
}
