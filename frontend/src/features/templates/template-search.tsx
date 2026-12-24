import {makeStyles, SearchBox} from '@fluentui/react-components';
import type {ReactElement, KeyboardEvent, Ref} from 'react';

import {belowSmall} from '@/components/breakpoints';

const useStyles = makeStyles({
  search: {width: '280px', maxWidth: 'none', [belowSmall]: {width: '100%'}},
});

// Fluent's clear button is not a real button, so it needs its own keys.
function pressWithKeyboard(event: KeyboardEvent<HTMLSpanElement>) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    event.currentTarget.click();
  }
}

interface TemplateSearchProps {
  value: string;
  onChange: (value: string) => void;
  ref: Ref<HTMLInputElement>;
}

export function TemplateSearch({
  value,
  onChange,
  ref,
}: TemplateSearchProps): ReactElement {
  const styles = useStyles();

  return (
    <SearchBox
      input={{ref}}
      className={styles.search}
      aria-label="Search templates"
      placeholder="Search templates"
      value={value}
      onChange={(_event, data) => onChange(data.value)}
      dismiss={
        value === ''
          ? null
          : {
              'aria-label': 'Clear search',
              tabIndex: 0,
              onKeyDown: pressWithKeyboard,
            }
      }
    />
  );
}
