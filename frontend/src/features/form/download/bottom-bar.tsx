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
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import type {
  KeyboardEvent,
  MouseEvent,
  ReactElement,
  ReactNode,
  RefObject,
} from 'react';

import {belowSmall} from '@/components/breakpoints';

import type {DocumentFormat} from '../form-api';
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

/**
 * Stops the second click of a double click. It asks for nothing more, even when
 * the first one's answer has already arrived.
 */
function stopRepeatedClick(event: MouseEvent) {
  if (event.detail > 1) {
    event.stopPropagation();
  }
}

/** Stops a held Enter from pressing a button again and again. */
function stopHeldKey(event: KeyboardEvent) {
  if (event.repeat && event.key === 'Enter') {
    event.preventDefault();
  }
}

interface BottomBarProps {
  blankCount: number;
  /** A message about the last download. */
  message: ReactNode;
  /** The kind of file being made, if one is. */
  preparing: DocumentFormat | undefined;
  /** Missing when there is nothing to clear. */
  onClear: (() => void) | undefined;
  onDownload: (format: DocumentFormat) => void;
  downloadRefs: Record<DocumentFormat, RefObject<HTMLButtonElement | null>>;
}

export function BottomBar({
  blankCount,
  message,
  preparing,
  onClear,
  onDownload,
  downloadRefs,
}: BottomBarProps): ReactElement {
  const styles = useStyles();
  // Lets each dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();

  return (
    <DrawerFooter
      className={styles.bar}
      onClickCapture={stopRepeatedClick}
      onKeyDownCapture={stopHeldKey}
    >
      {message}
      <div className={styles.row}>
        <Caption1 className={styles.count}>{countText(blankCount)}</Caption1>
        {onClear && (
          <Button {...restoreFocusTarget} appearance="subtle" onClick={onClear}>
            Clear answers
          </Button>
        )}
        <div className={styles.downloads}>
          {(['pdf', 'word'] as const).map((format) => (
            <DownloadButton
              key={format}
              format={format}
              preparing={preparing}
              onDownload={onDownload}
              buttonRef={downloadRefs[format]}
            />
          ))}
        </div>
      </div>
    </DrawerFooter>
  );
}
