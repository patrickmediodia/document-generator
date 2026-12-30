/* Announces the wait for templates and previews the selected layout. */
import {use} from 'react';
import type {ReactElement} from 'react';
import {
  Card,
  makeStyles,
  mergeClasses,
  Skeleton,
  SkeletonItem,
  skeletonItemClassNames,
  tokens,
} from '@fluentui/react-components';

import {LoadingMessage} from '@/components/loading-message';
import {useLongWait} from '@/components/use-long-wait';

import {useCardStyles} from './card-styles';
import type {View} from '../gallery-context';
import {SignedInContext} from '../signed-in';
import {columns, narrow} from './table-layout';

const useStyles = makeStyles({
  placeholders: {
    [`& .${skeletonItemClassNames.root}::after`]: {
      animationIterationCount: '1',
      '@media (prefers-reduced-motion: reduce)': {animationName: 'none'},
    },
  },
  lines: {gridColumn: 'span 2', paddingInlineEnd: tokens.spacingHorizontalM},
  name: {width: '70%'},
  fields: {width: '35%'},
  date: {width: '55%'},
  signedIn: {
    gridTemplateColumns: `1fr ${columns.fields} ${columns.date} ${columns.uploader} ${columns.hash} ${columns.actions}`,
  },
  row: {
    display: 'grid',
    gridTemplateColumns: `1fr ${columns.fields} ${columns.date} ${columns.hash} ${columns.actions}`,
    alignItems: 'center',
    paddingBlock: tokens.spacingVerticalL,
    paddingInline: tokens.spacingHorizontalS,
    borderBottom: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
    [narrow]: {
      gridTemplateColumns: '1fr',
      rowGap: tokens.spacingVerticalS,
    },
  },
});

function PlaceholderCard() {
  const layout = useCardStyles();
  const styles = useStyles();
  return (
    <Card className={layout.card}>
      <div className={layout.preview} />
      <div className={mergeClasses(layout.text, styles.lines)}>
        <SkeletonItem size={16} className={styles.name} />
        <SkeletonItem size={12} className={styles.fields} />
        <SkeletonItem size={12} className={styles.date} />
      </div>
    </Card>
  );
}

function PlaceholderRow() {
  const signedIn = use(SignedInContext);
  const styles = useStyles();
  return (
    <div className={mergeClasses(styles.row, signedIn && styles.signedIn)}>
      <SkeletonItem size={16} className={styles.name} />
      <SkeletonItem size={12} className={styles.fields} />
      <SkeletonItem size={12} className={styles.date} />
      {signedIn && <SkeletonItem size={12} className={styles.name} />}
      <SkeletonItem size={12} className={styles.name} />
      <SkeletonItem size={12} className={styles.date} />
    </div>
  );
}

export function LoadingTemplates({view}: {view: View}): ReactElement {
  const showPlaceholders = useLongWait(200);
  const layout = useCardStyles();
  const styles = useStyles();
  const gallery = view === 'Gallery';
  const Placeholder = gallery ? PlaceholderCard : PlaceholderRow;
  return (
    <>
      <LoadingMessage message="Loading templates…" />
      {showPlaceholders && (
        <Skeleton
          aria-hidden
          className={mergeClasses(styles.placeholders, gallery && layout.grid)}
        >
          {['first', 'second', 'third', 'fourth'].map((key) => (
            <Placeholder key={key} />
          ))}
        </Skeleton>
      )}
    </>
  );
}
