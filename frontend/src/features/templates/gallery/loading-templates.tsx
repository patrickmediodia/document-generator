/* Placeholder cards while the list of templates loads. */
import type {ReactElement} from 'react';
import {
  Card,
  makeStyles,
  mergeClasses,
  Skeleton,
  SkeletonItem,
  tokens,
} from '@fluentui/react-components';

import {LoadingMessage} from '@/components/loading-message';
import {useLongWait} from '@/components/use-long-wait';

import {useCardStyles} from './card-styles';

const message = 'Loading templates…';

const useStyles = makeStyles({
  // Spans the column that a card gives its delete button.
  lines: {gridColumn: 'span 2', paddingInlineEnd: tokens.spacingHorizontalM},
  name: {width: '70%'},
  fields: {width: '35%'},
  date: {width: '55%'},
});

function PlaceholderCards() {
  const layout = useCardStyles();
  const styles = useStyles();

  return (
    <Skeleton className={layout.grid} aria-label={message}>
      {['first', 'second', 'third', 'fourth'].map((key) => (
        <Card key={key} className={layout.card}>
          <div className={layout.preview} />
          <div className={mergeClasses(layout.text, styles.lines)}>
            <SkeletonItem size={16} className={styles.name} />
            <SkeletonItem size={12} className={styles.fields} />
            <SkeletonItem size={12} className={styles.date} />
          </div>
        </Card>
      ))}
    </Skeleton>
  );
}

export function LoadingTemplates(): ReactElement {
  const showPlaceholders = useLongWait();

  return (
    <>
      <LoadingMessage message={message} />
      {showPlaceholders && <PlaceholderCards />}
    </>
  );
}
