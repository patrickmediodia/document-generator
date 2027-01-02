/* The bar over every page, with the app's name. */
import type {ReactElement, ReactNode} from 'react';
import {
  Body1Strong,
  makeStyles,
  tokens,
  useModalAttributes,
} from '@fluentui/react-components';

import {appName} from '@/app-name.json';
import {belowLarge, belowSmall} from '@/components/breakpoints';
import illustration from '@/components/document.svg?no-inline';

const useStyles = makeStyles({
  bar: {
    boxSizing: 'border-box',
    height: '48px',
    flexShrink: 0,
    display: 'flex',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalS,
    paddingInline: tokens.spacingHorizontalXXXL,
    backgroundColor: tokens.colorNeutralBackground1,
    borderBottomWidth: tokens.strokeWidthThin,
    borderBottomStyle: 'solid',
    borderBottomColor: tokens.colorNeutralStroke2,
    [belowLarge]: {paddingInline: tokens.spacingHorizontalXXL},
    [belowSmall]: {paddingInline: tokens.spacingHorizontalL},
  },
  title: {flexShrink: 0},
  logo: {
    width: '36px',
    height: '36px',
    flexShrink: 0,
    marginInline: '-6px',
  },
});

export function AppBar({children}: {children: ReactNode}): ReactElement {
  // Keep Fluent’s focus manager alive when a session check hides a modal.
  useModalAttributes();
  const styles = useStyles();

  return (
    <header className={styles.bar}>
      <img alt="" src={illustration} className={styles.logo} />
      <Body1Strong className={styles.title}>{appName}</Body1Strong>
      {children}
    </header>
  );
}
