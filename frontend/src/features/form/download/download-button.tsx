/* One of the footer's download buttons. */
import {
  Button,
  makeStyles,
  mergeClasses,
  Spinner,
  tokens,
  useMergedRefs,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {ArrowDownloadRegular} from '@fluentui/react-icons';
import type {ReactElement, RefObject} from 'react';

import {belowSmall} from '@/components/breakpoints';

import type {DocumentFormat} from '@/api/types.gen';

const buttons = {
  word: {label: 'Download Word file', appearance: 'primary'},
  pdf: {label: 'Download PDF', appearance: 'secondary'},
} as const satisfies Record<DocumentFormat, object>;

// Fluent's disabled colors are set for each of these states.
const usualText = {color: tokens.colorNeutralForeground1};
const usualForcedText = {color: 'ButtonText'};

const useStyles = makeStyles({
  button: {
    // A long label breaks into lines instead of leaving the drawer.
    maxWidth: '100%',
    overflowWrap: 'anywhere',
    [belowSmall]: {width: '100%'},
  },
  // Both labels share one cell, so the button is as wide as its usual label.
  labels: {display: 'grid', justifyItems: 'center'},
  label: {gridArea: '1 / 1'},
  unseen: {visibility: 'hidden'},
  // "Preparing…" says what is going on, so it is as readable as other text,
  // though the button is disabled.
  making: {
    ...usualText,
    ':hover': usualText,
    ':hover:active,:active:focus-visible': usualText,
    '@media (forced-colors: active)': {
      ...usualForcedText,
      ':hover': usualForcedText,
      ':hover:active,:active:focus-visible': usualForcedText,
    },
  },
});

interface DownloadButtonProps {
  format: DocumentFormat;
  /**
   * The kind of file being made, or null while none can be asked for. Either
   * way no other can be asked.
   */
  preparing: DocumentFormat | null | undefined;
  /** A download cannot work just now, so no button stands out. */
  isBlocked: boolean;
  onDownload: (format: DocumentFormat) => void;
  buttonRef: RefObject<HTMLButtonElement | null>;
}

export function DownloadButton({
  format,
  preparing,
  isBlocked,
  onDownload,
  buttonRef,
}: DownloadButtonProps): ReactElement {
  const styles = useStyles();
  // Lets the dialog give focus back to the button that opened it.
  const restoreFocusTarget = useRestoreFocusTarget();
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const ref = useMergedRefs(buttonRef);
  const {label, appearance} = buttons[format];
  const isMaking = preparing === format;

  return (
    <Button
      {...restoreFocusTarget}
      ref={ref}
      className={mergeClasses(styles.button, isMaking && styles.making)}
      appearance={isBlocked ? 'secondary' : appearance}
      // Said once by the announcement, so the spinner is not read too.
      icon={
        isMaking ? (
          <Spinner size="tiny" aria-hidden />
        ) : (
          <ArrowDownloadRegular />
        )
      }
      disabledFocusable={preparing !== undefined}
      onClick={() => onDownload(format)}
    >
      {isMaking ? (
        <span className={styles.labels}>
          <span
            aria-hidden
            className={mergeClasses(styles.label, styles.unseen)}
          >
            {label}
          </span>
          <span className={styles.label}>Preparing…</span>
        </span>
      ) : (
        label
      )}
    </Button>
  );
}
