/* One of the footer's download buttons. */
import {
  Button,
  makeStyles,
  useMergedRefs,
  useRestoreFocusTarget,
} from '@fluentui/react-components';
import {ArrowDownloadRegular} from '@fluentui/react-icons';
import type {ReactElement, RefObject} from 'react';

import {belowSmall} from '@/components/breakpoints';

import type {DocumentFormat} from '../form-api';

const buttons = {
  word: {label: 'Download Word file', appearance: 'primary'},
  pdf: {label: 'Download PDF', appearance: 'secondary'},
} as const satisfies Record<DocumentFormat, object>;

const useStyles = makeStyles({
  button: {
    // A long label breaks into lines instead of leaving the drawer.
    maxWidth: '100%',
    overflowWrap: 'anywhere',
    [belowSmall]: {width: '100%'},
  },
});

interface DownloadButtonProps {
  format: DocumentFormat;
  /** The kind of file being made. Until it arrives, no other can be asked. */
  preparing: DocumentFormat | undefined;
  onDownload: (format: DocumentFormat) => void;
  buttonRef: RefObject<HTMLButtonElement | null>;
}

export function DownloadButton({
  format,
  preparing,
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

  return (
    <Button
      {...restoreFocusTarget}
      ref={ref}
      className={styles.button}
      appearance={appearance}
      icon={<ArrowDownloadRegular />}
      disabledFocusable={preparing !== undefined}
      onClick={() => onDownload(format)}
    >
      {preparing === format ? 'Preparing…' : label}
    </Button>
  );
}
