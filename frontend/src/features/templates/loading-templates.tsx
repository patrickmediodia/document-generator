import type {ReactElement} from 'react';
import {
  Caption1,
  Card,
  makeStyles,
  Skeleton,
  SkeletonItem,
  tokens,
  useAnnounce,
} from '@fluentui/react-components';
import {useEffect, useState} from 'react';

import {useCardStyles} from './card-styles';

const message = 'Loading templates…';

const useStyles = makeStyles({
  message: {color: tokens.colorNeutralForeground3},
});

/** True once a wait is long enough that placeholders will not just flash. */
function useLongWait() {
  const [isLong, setIsLong] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setIsLong(true), 1000);
    return () => clearTimeout(timer);
  }, []);
  return isLong;
}

function PlaceholderCards() {
  const layout = useCardStyles();

  return (
    <Skeleton className={layout.grid} aria-label={message}>
      {['first', 'second', 'third', 'fourth'].map((key) => (
        <Card key={key} className={layout.card}>
          <div className={layout.preview} />
          <div className={layout.text}>
            <SkeletonItem size={16} />
            <SkeletonItem size={12} />
            <SkeletonItem size={12} />
          </div>
        </Card>
      ))}
    </Skeleton>
  );
}

export function LoadingTemplates(): ReactElement {
  const styles = useStyles();
  const {announce} = useAnnounce();
  const showPlaceholders = useLongWait();

  // Text that is on the page from the start is not announced by itself.
  useEffect(() => {
    announce(message, {polite: true, batchId: 'loading-templates'});
  }, [announce]);

  return (
    <>
      <Caption1 className={styles.message}>{message}</Caption1>
      {showPlaceholders && <PlaceholderCards />}
    </>
  );
}
