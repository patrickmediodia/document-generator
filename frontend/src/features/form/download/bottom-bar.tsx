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
import type {ReactElement, ReactNode, RefObject} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {countsOncePerPress} from '@/components/repeated-presses';

import type {DocumentFormat} from '@/api/types.gen';
import {DownloadButton} from './download-button';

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
  downloads: {
    display: 'flex',
    flexWrap: 'wrap',
    justifyContent: 'flex-end',
    columnGap: tokens.spacingHorizontalS,
    rowGap: tokens.spacingVerticalS,
    marginInlineStart: 'auto',
    [belowSmall]: {width: '100%'},
  },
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
  /**
   * The kind of file being made, if one is, or null while none can be asked
   * for.
   */
  preparing: DocumentFormat | null | undefined;
  /** A download cannot work just now. */
  isBlocked: boolean;
  /** Missing when there is nothing to clear. */
  onClear: (() => void) | undefined;
  onDownload: (format: DocumentFormat) => void;
  downloadRefs: Record<DocumentFormat, RefObject<HTMLButtonElement | null>>;
  clearRef: RefObject<HTMLButtonElement | null>;
}

export function BottomBar({
  blankCount,
  message,
  preparing,
  isBlocked,
  onClear,
  onDownload,
  downloadRefs,
  clearRef,
}: BottomBarProps): ReactElement {
  const styles = useStyles();
  // Lets each dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  // Fluent types a ref as never with React 19.3 types.
  const clearButtonRef = useMergedRefs(clearRef);

  return (
    <DrawerFooter className={styles.bar} {...countsOncePerPress}>
      {message}
      <div className={styles.row}>
        <Caption1 className={styles.count}>{countText(blankCount)}</Caption1>
        {onClear && (
          <Button
            {...restoreFocusTarget}
            ref={clearButtonRef}
            appearance="subtle"
            onClick={onClear}
          >
            Clear answers
          </Button>
        )}
        <div className={styles.downloads}>
          {(['pdf', 'word'] as const).map((format) => (
            <DownloadButton
              key={format}
              format={format}
              preparing={preparing}
              isBlocked={isBlocked}
              onDownload={onDownload}
              buttonRef={downloadRefs[format]}
            />
          ))}
        </div>
      </div>
    </DrawerFooter>
  );
}
