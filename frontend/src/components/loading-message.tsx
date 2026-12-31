/* Says that something is loading, to the eye and to a screen reader. */
import {
  Caption1,
  makeStyles,
  tokens,
  useAnnounce,
} from '@fluentui/react-components';
import {useEffect} from 'react';
import type {ReactElement} from 'react';

const useStyles = makeStyles({
  message: {color: tokens.colorNeutralForeground3},
});

interface LoadingMessageProps {
  message: string;
  children?: ReactElement;
}

export function LoadingMessage({
  message,
  children,
}: LoadingMessageProps): ReactElement {
  const styles = useStyles();
  const {announce} = useAnnounce();

  // Text that is on the page from the start is not announced by itself.
  useEffect(() => {
    announce(message, {polite: true, batchId: 'loading'});
  }, [announce, message]);

  return children ?? <Caption1 className={styles.message}>{message}</Caption1>;
}
