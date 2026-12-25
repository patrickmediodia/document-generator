/* The centered column that the header, the form and the bottom bar share. */
import {makeStyles, mergeClasses, tokens} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

const useStyles = makeStyles({
  // The app bar's side padding.
  gutter: {
    paddingInline: tokens.spacingHorizontalXXXL,
    [belowLarge]: {paddingInline: tokens.spacingHorizontalXXL},
    [belowSmall]: {paddingInline: tokens.spacingHorizontalL},
  },
  noGutterOnPhone: {[belowSmall]: {paddingInline: 0}},
  column: {maxWidth: '720px', marginInline: 'auto'},
});

interface ColumnProps {
  children: ReactNode;
  /** Lets the content reach the window's sides on a phone. */
  fillsPhone?: boolean;
}

export function Column({
  children,
  fillsPhone = false,
}: ColumnProps): ReactElement {
  const styles = useStyles();

  return (
    <div
      className={mergeClasses(
        styles.gutter,
        fillsPhone && styles.noGutterOnPhone,
      )}
    >
      <div className={styles.column}>{children}</div>
    </div>
  );
}
