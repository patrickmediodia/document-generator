/* Shows the list wait in Gallery and Table. */
import {use} from 'react';
import type {ReactElement} from 'react';
import {
  makeStyles,
  mergeClasses,
  Skeleton,
  SkeletonItem,
  skeletonItemClassNames,
  tokens,
} from '@fluentui/react-components';

import {LoadingState} from '@/components/loading-state';
import {useLongWait} from '@/components/use-long-wait';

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
  const styles = useStyles();
  const table = view === 'Table';
  return (
    <>
      <LoadingState message="Loading templates…" inline={table} />
      {table && showPlaceholders && (
        <Skeleton aria-hidden className={styles.placeholders}>
          {['first', 'second', 'third', 'fourth'].map((key) => (
            <PlaceholderRow key={key} />
          ))}
        </Skeleton>
      )}
    </>
  );
}
