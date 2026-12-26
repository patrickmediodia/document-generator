/* Says how many templates a search has found. */
import {Caption1, makeStyles, tokens} from '@fluentui/react-components';
import type {ReactElement} from 'react';

const useStyles = makeStyles({
  count: {
    color: tokens.colorNeutralForeground3,
    // Takes no room, not even the gap, and is still there to announce into.
    ':empty': {position: 'absolute'},
  },
});

interface TemplateCountProps {
  shown: number;
  total: number;
  isSearching: boolean;
}

/** Stays on the page, even when empty, so that a changed count is announced. */
export function TemplateCount({
  shown,
  total,
  isSearching,
}: TemplateCountProps): ReactElement {
  const styles = useStyles();
  const noun = total === 1 ? 'template' : 'templates';
  const count = isSearching ? `${shown} of ${total}` : `${total}`;

  return (
    <Caption1 role="status" className={styles.count}>
      {total > 0 && `${count} ${noun}`}
    </Caption1>
  );
}
