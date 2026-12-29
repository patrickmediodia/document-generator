/*
 * A list to choose from that also takes other text. It replaces what a person
 * typed only with an option that they choose by Enter or pointer, or, on
 * leaving, with the one that differs from it only in capitals. The template's
 * own text stays as it is spelled.
 */
import {Combobox, makeStyles, Option} from '@fluentui/react-components';
import type {ComboboxProps, SelectionEvents} from '@fluentui/react-components';
import {useState} from 'react';
import type {ReactElement} from 'react';

import type {ControlProps} from './field-control';
import {listSpelling} from './list-spelling';
import {keyed} from './option-list';

const useStyles = makeStyles({combobox: {minWidth: 0}});

/**
 * Fluent also "selects" on Tab, on Space after moving through the list, and
 * reports no selection while someone types.
 */
function isChoice(event: SelectionEvents): boolean {
  return 'key' in event ? event.key === 'Enter' : event.type === 'click';
}

interface ComboboxControlProps extends ControlProps<string> {
  options: readonly string[];
  /** The template's own text. */
  start: string;
}

export function ComboboxControl({
  value,
  start,
  options,
  onChange,
  onBlur,
  ...field
}: ComboboxControlProps &
  Omit<ComboboxProps, keyof ComboboxControlProps>): ReactElement {
  const styles = useStyles();
  const [isOpen, setIsOpen] = useState(false);
  /** What was typed since the list closed, which the options must start with. */
  const [typed, setTyped] = useState('');
  const matches = options.filter((option) =>
    option.toLowerCase().startsWith(typed.trim().toLowerCase()),
  );

  function close() {
    setIsOpen(false);
    setTyped('');
  }

  return (
    <Combobox
      {...field}
      className={styles.combobox}
      freeform
      autoComplete="off"
      placeholder="Choose or type"
      // An empty list is not shown.
      open={isOpen && matches.length > 0}
      onOpenChange={(_event, data) => {
        if (data.open) {
          setIsOpen(true);
        } else {
          close();
        }
      }}
      value={value}
      selectedOptions={options.includes(value) ? [value] : []}
      onChange={(event) => {
        setTyped(event.target.value);
        onChange(event.target.value);
      }}
      onOptionSelect={(event, data) => {
        if (isChoice(event)) {
          onChange(data.optionValue ?? '');
          close();
        }
      }}
      onBlur={() => {
        close();
        const listed =
          value === start ? undefined : listSpelling(options, value);
        if (listed !== undefined && listed !== value) {
          onChange(listed);
        }
        onBlur();
      }}
    >
      {keyed(matches).map(({key, option}) => (
        <Option key={key}>{option}</Option>
      ))}
    </Combobox>
  );
}
