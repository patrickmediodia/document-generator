/* What the recycle bin holds, or why there is nothing to show. */
import {Body1, Button, makeStyles, tokens} from '@fluentui/react-components';
import {
  BinRecycleRegular,
  PlugDisconnectedRegular,
} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import type {DeletedTemplate} from '@/api/types.gen';
import {CenteredState} from '@/components/centered-state';
import {LoadingMessage} from '@/components/loading-message';
import {countsOncePerPress} from '@/components/repeated-presses';

import {BinRow} from './bin-row';
import type {RowActions} from './bin-row';
import type {ListState} from '../use-server-list';

const useStyles = makeStyles({
  list: {
    listStyleType: 'none',
    margin: 0,
    padding: 0,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalS,
  },
  total: {color: tokens.colorNeutralForeground3},
});

interface BinContentsProps extends RowActions {
  list: ListState<DeletedTemplate>;
  restoring: ReadonlySet<string>;
  onRetry: () => void;
}

const units = ['KB', 'MB', 'GB'] as const;

function formatSize(bytes: number): string {
  let size = bytes / 1024;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  const digits = new Intl.NumberFormat('en', {maximumFractionDigits: 1});
  return `${digits.format(size)} ${units[unit] ?? 'GB'}`;
}

function totalOf(sizes: number[]) {
  const noun = sizes.length === 1 ? 'template' : 'templates';
  const bytes = sizes.reduce((sum, size) => sum + size, 0);
  return `${sizes.length} ${noun}, ${formatSize(bytes)}`;
}

export function BinContents({
  list,
  restoring,
  onRetry,
  ...actions
}: BinContentsProps): ReactElement {
  const styles = useStyles();
  if (list.status === 'loading') {
    return <LoadingMessage message="Loading the recycle bin…" />;
  }
  if (list.status === 'failed') {
    return (
      <CenteredState
        role="alert"
        icon={<PlugDisconnectedRegular />}
        title="Couldn't load the recycle bin"
        action={
          <Button appearance="primary" onClick={onRetry}>
            Try again
          </Button>
        }
      >
        {list.reason ?? 'Check that the app is running, then try again.'}
      </CenteredState>
    );
  }
  if (list.templates.length === 0) {
    return (
      <CenteredState
        icon={<BinRecycleRegular />}
        title="The recycle bin is empty."
      >
        Deleted templates appear here for 30 days.
      </CenteredState>
    );
  }
  return (
    <>
      <Body1 className={styles.total}>
        {totalOf(list.templates.map(({size}) => size))}
      </Body1>
      <ul role="list" className={styles.list} {...countsOncePerPress}>
        {list.templates.map((template) => (
          <BinRow
            key={template.id}
            {...actions}
            template={template}
            isRestoring={restoring.has(template.id)}
          />
        ))}
      </ul>
    </>
  );
}
