/* Centers a loading message and shows progress on longer waits. */
import {makeStyles, Spinner, Subtitle2} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {LoadingMessage} from './loading-message';
import {useLongWait} from './use-long-wait';

const useStyles = makeStyles({
  center: {flexGrow: 1, display: 'grid', placeItems: 'center'},
  ring: {
    '@media (prefers-reduced-motion: reduce)': {animationName: 'none'},
  },
});

interface LoadingStateProps {
  message: string;
  /** Keep the same wait while a layout shows its own placeholders. */
  inline?: boolean;
}

export function LoadingState({
  message,
  inline = false,
}: LoadingStateProps): ReactElement {
  const styles = useStyles();
  const showSpinner = useLongWait();
  if (inline) {
    return <LoadingMessage message={message} />;
  }
  return (
    <LoadingMessage message={message}>
      <div className={styles.center}>
        {showSpinner ? (
          <Spinner
            label={message}
            labelPosition="below"
            spinner={{className: styles.ring}}
          />
        ) : (
          <Subtitle2>{message}</Subtitle2>
        )}
      </div>
    </LoadingMessage>
  );
}
