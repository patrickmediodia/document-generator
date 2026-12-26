/* The box that searches templates by name. */
import {makeStyles, SearchBox, useMergedRefs} from '@fluentui/react-components';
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
  // As in upload-button.tsx, Fluent types this ref as never. Passing it through
  // the input slot instead would take the ref that the clear button needs.
  const inputRef = useMergedRefs(ref);

  return (
    <SearchBox
      ref={inputRef}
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
