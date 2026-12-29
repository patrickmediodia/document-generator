/* One deleted template in the recycle bin's list. */
import {
  Body1,
  Button,
  Caption1,
  makeStyles,
  tokens,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {memo} from 'react';
import type {ReactElement} from 'react';

import type {DeletedTemplate} from '@/api/types.gen';
import {belowSmall} from '@/components/breakpoints';

import {nameId} from './bin-name-id';
import {formatDate} from '../format-date';
import {Uploader} from '../uploader';

const useStyles = makeStyles({
  row: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: tokens.spacingHorizontalL,
    padding: tokens.spacingHorizontalL,
    borderRadius: tokens.borderRadiusMedium,
    backgroundColor: tokens.colorNeutralBackground1,
    boxShadow: tokens.shadow4,
    // Seen only in forced colors, which drop the shadow.
    outline: `${tokens.strokeWidthThin} solid ${tokens.colorTransparentStroke}`,
    // Rows out of sight are not drawn, so a long list scrolls smoothly.
    contentVisibility: 'auto',
    containIntrinsicSize: 'auto 96px',
    [belowSmall]: {padding: tokens.spacingHorizontalM},
  },
  text: {
    minWidth: 0,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalXXS,
  },
  name: {
    margin: 0,
    overflowWrap: 'anywhere',
    fontSize: tokens.fontSizeBase400,
    lineHeight: tokens.lineHeightBase400,
    // Clear of the message that stays at the top of the window.
    scrollMarginTop: '160px',
  },
  detail: {color: tokens.colorNeutralForeground3},
  actions: {
    display: 'flex',
    flexWrap: 'wrap',
    gap: tokens.spacingHorizontalS,
  },
});

function removedIn(days: number) {
  if (days === 0) {
    return 'within a day';
  }
  return days === 1 ? 'in 1 day' : `in ${days} days`;
}

export interface RowActions {
  onRestore: (template: DeletedTemplate) => void;
  onPurge: (template: DeletedTemplate) => void;
}

interface BinRowProps extends RowActions {
  template: DeletedTemplate;
  isRestoring: boolean;
}

function Row({
  template,
  isRestoring,
  onRestore,
  onPurge,
}: BinRowProps): ReactElement {
  const styles = useStyles();
  // Lets the question give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  const {id, name, deleted_at: deletedAt, days_left: daysLeft} = template;

  return (
    <li className={styles.row}>
      <div className={styles.text}>
        <Body1 as="h2" id={nameId(id)} tabIndex={-1} className={styles.name}>
          <strong>{name}</strong>
        </Body1>
        <Caption1 className={styles.detail}>
          Deleted on <time dateTime={deletedAt}>{formatDate(deletedAt)}</time>
        </Caption1>
        <Uploader name={template.uploaded_by} />
        <Caption1 className={styles.detail}>
          {`Removed for good ${removedIn(daysLeft)}`}
        </Caption1>
      </div>
      <div className={styles.actions}>
        <Button
          aria-label={`Restore ${name}`}
          disabledFocusable={isRestoring}
          onClick={() => onRestore(template)}
        >
          {isRestoring ? 'Restoring…' : 'Restore'}
        </Button>
        {template.may_delete && (
          <Button
            {...restoreFocusTarget}
            appearance="subtle"
            aria-label={`Delete for good: ${name}`}
            onClick={() => onPurge(template)}
          >
            Delete for good
          </Button>
        )}
      </div>
    </li>
  );
}

/** Drawn anew only when its own template changes, so a long list stays quick. */
export const BinRow = memo(Row);
