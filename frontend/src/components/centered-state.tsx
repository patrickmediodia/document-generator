/* A state that fills the room it has: an icon, words and what to do. */
import {Body1, makeStyles, Subtitle2, tokens} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

const useStyles = makeStyles({
  state: {
    flexGrow: 1,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    textAlign: 'center',
    rowGap: tokens.spacingVerticalS,
    paddingBlock: tokens.spacingVerticalXXXL,
    paddingInline: tokens.spacingHorizontalXL,
  },
  icon: {
    display: 'flex',
    fontSize: '48px',
    color: tokens.colorNeutralForeground3,
  },
  title: {margin: 0, maxWidth: '100%', overflowWrap: 'anywhere'},
  body: {maxWidth: '400px', color: tokens.colorNeutralForeground2},
  action: {marginTop: tokens.spacingVerticalS},
});

interface CenteredStateProps {
  icon: ReactElement;
  /** Missing where a heading above already names the state. */
  title?: string;
  /** The explanation under the title. */
  children: ReactNode;
  action?: ReactNode;
  /** Set to "alert" when the state reports a failure. */
  role?: 'alert';
}

/** Fills the space left with an explanation and what to do next. */
export function CenteredState({
  icon,
  title,
  children,
  action,
  role,
}: CenteredStateProps): ReactElement {
  const styles = useStyles();

  return (
    <div className={styles.state} role={role}>
      <span className={styles.icon}>{icon}</span>
      {title !== undefined && (
        <Subtitle2 as="h2" className={styles.title}>
          {title}
        </Subtitle2>
      )}
      <Body1 align="center" className={styles.body}>
        {children}
      </Body1>
      {action !== undefined && <div className={styles.action}>{action}</div>}
    </div>
  );
}
