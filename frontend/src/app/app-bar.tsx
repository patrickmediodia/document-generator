/* The bar over every page, with the app's name. */
import type {ReactElement, ReactNode} from 'react';
import {
  Body1Strong,
  makeStyles,
  tokens,
  useModalAttributes,
} from '@fluentui/react-components';
import {DocumentTextRegular} from '@fluentui/react-icons';

import {appName} from '@/app-name.json';
import {belowLarge, belowSmall} from '@/components/breakpoints';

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
  icon: {flexShrink: 0, fontSize: '24px', color: tokens.colorBrandForeground1},
});

export function AppBar({children}: {children: ReactNode}): ReactElement {
  // Keep Fluent’s focus manager alive when a session check hides a modal.
  useModalAttributes();
  const styles = useStyles();

  return (
    <header className={styles.bar}>
      <DocumentTextRegular className={styles.icon} />
      <Body1Strong>{appName}</Body1Strong>
      {children}
    </header>
  );
}
