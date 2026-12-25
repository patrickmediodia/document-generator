/*
 * The bar under the form: the latest message, the count of blank fields and the
 * buttons.
 */
import {
  Button,
  Caption1,
  makeStyles,
  tokens,
  useMergedRefs,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {ArrowDownloadRegular} from '@fluentui/react-icons';
import {useRef} from 'react';
import type {ReactElement, ReactNode, RefObject} from 'react';

import {belowSmall} from '@/components/breakpoints';

import {Column} from '../column';
import {useScrollPadding} from './use-scroll-padding';

const useStyles = makeStyles({
  bar: {
    position: 'sticky',
    bottom: 0,
    zIndex: 1,
    // At the window's bottom edge under a short form too.
    marginTop: 'auto',
    paddingBlock: tokens.spacingVerticalM,
    backgroundColor: tokens.colorNeutralBackground1,
    borderTopWidth: tokens.strokeWidthThin,
    borderTopStyle: 'solid',
    borderTopColor: tokens.colorNeutralStroke2,
    '@media (max-height: 479px)': {position: 'static'},
  },
  content: {
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalS,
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
  /** Missing when there is nothing to clear. */
  onClear: (() => void) | undefined;
  onDownload: () => void;
  downloadRef: RefObject<HTMLButtonElement | null>;
}

export function BottomBar({
  blankCount,
  message,
  isPreparing,
  onClear,
  onDownload,
  downloadRef,
}: BottomBarProps): ReactElement {
  const styles = useStyles();
  const barRef = useRef<HTMLDivElement>(null);
  // Lets each dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  useScrollPadding(barRef);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const buttonRef = useMergedRefs(downloadRef);

  return (
    <div ref={barRef} className={styles.bar}>
      <Column>
        <div className={styles.content}>
          {message}
          <div className={styles.row}>
            <Caption1 className={styles.count}>
              {countText(blankCount)}
            </Caption1>
            {onClear && (
              <Button
                {...restoreFocusTarget}
                appearance="subtle"
                onClick={onClear}
              >
                Clear answers
              </Button>
            )}
            <Button
              {...restoreFocusTarget}
              ref={buttonRef}
              className={styles.download}
              appearance="primary"
              icon={<ArrowDownloadRegular />}
              disabledFocusable={isPreparing}
              onClick={onDownload}
            >
              {isPreparing ? 'Preparing…' : 'Download Word file'}
            </Button>
          </div>
        </div>
      </Column>
    </div>
  );
}
