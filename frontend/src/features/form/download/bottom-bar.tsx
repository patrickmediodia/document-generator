/*
 * The drawer's footer: the latest message, the count of blank fields and the
 * buttons.
 */
import {
  Button,
  Caption1,
  DrawerFooter,
  makeStyles,
  tokens,
  useMergedRefs,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {ArrowDownloadRegular} from '@fluentui/react-icons';
import type {ReactElement, ReactNode, RefObject} from 'react';

import {belowSmall} from '@/components/breakpoints';

const useStyles = makeStyles({
  bar: {
    flexDirection: 'column',
    alignItems: 'stretch',
    rowGap: tokens.spacingVerticalS,
    borderTopWidth: tokens.strokeWidthThin,
    borderTopStyle: 'solid',
    borderTopColor: tokens.colorNeutralStroke2,
  },
  row: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalS,
    rowGap: tokens.spacingVerticalS,
  },
  count: {marginInlineEnd: 'auto', color: tokens.colorNeutralForeground2},
  download: {[belowSmall]: {width: '100%'}},
});

function countText(count: number) {
  if (count === 0) {
    return 'No blank fields';
  }
  return count === 1 ? '1 blank field' : `${count} blank fields`;
}

interface BottomBarProps {
  blankCount: number;
  /** A message about the last download. */
  message: ReactNode;
  isPreparing: boolean;
  /** A download cannot work just now. */
  isBlocked: boolean;
  /** Missing when there is nothing to clear. */
  onClear: (() => void) | undefined;
  onDownload: () => void;
  downloadRef: RefObject<HTMLButtonElement | null>;
}

export function BottomBar({
  blankCount,
  message,
  isPreparing,
  isBlocked,
  onClear,
  onDownload,
  downloadRef,
}: BottomBarProps): ReactElement {
  const styles = useStyles();
  // Lets each dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const buttonRef = useMergedRefs(downloadRef);

  return (
    <DrawerFooter className={styles.bar}>
      {message}
      <div className={styles.row}>
        <Caption1 className={styles.count}>{countText(blankCount)}</Caption1>
        {onClear && (
          <Button {...restoreFocusTarget} appearance="subtle" onClick={onClear}>
            Clear answers
          </Button>
        )}
        <Button
          {...restoreFocusTarget}
          ref={buttonRef}
          className={styles.download}
          appearance={isBlocked ? 'secondary' : 'primary'}
          icon={<ArrowDownloadRegular />}
          disabledFocusable={isPreparing}
          onClick={onDownload}
        >
          {isPreparing ? 'Preparing…' : 'Download Word file'}
        </Button>
      </div>
    </DrawerFooter>
  );
}
