/*
 * A dialog that asks before going on. It opens with focus on the button that
 * changes nothing.
 */
import {
  Button,
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogSurface,
  DialogTitle,
} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

import {useDialogStyles} from '@/components/dialog-styles';

/**
 * Focuses the button after the dialog has focused its first focusable element.
 * Focus already on one of the buttons stays, as the person may have moved it.
 */
function takeFocus(button: HTMLButtonElement | null) {
  if (button) {
    requestAnimationFrame(() => {
      if (button.parentElement?.contains(document.activeElement) !== true) {
        button.focus();
      }
    });
  }
}

/** Takes focus from the button before it, which the dialog focused first. */
function takeFocusFirst(button: HTMLButtonElement | null) {
  if (button) {
    requestAnimationFrame(() => button.focus());
  }
}

interface ConfirmDialogProps {
  title: string;
  children: ReactNode;
  stayLabel: string;
  goOnLabel: string;
  /** Makes the button that stays the main one, and puts it last. */
  isStayMain?: boolean;
  onStay: () => void;
  onGoOn: () => void;
  /** Escape. */
  onDismiss: () => void;
}

export function ConfirmDialog({
  title,
  children,
  stayLabel,
  goOnLabel,
  isStayMain = false,
  onStay,
  onGoOn,
  onDismiss,
}: ConfirmDialogProps): ReactElement {
  const layout = useDialogStyles();
  const stay = (
    <Button
      ref={isStayMain ? takeFocusFirst : takeFocus}
      appearance={isStayMain ? 'primary' : 'secondary'}
      onClick={onStay}
    >
      {stayLabel}
    </Button>
  );
  const goOn = (
    <Button appearance={isStayMain ? 'secondary' : 'primary'} onClick={onGoOn}>
      {goOnLabel}
    </Button>
  );

  return (
    <Dialog
      open
      onOpenChange={(_event, data) => {
        // A click outside does not close: the second click of a double click
        // lands there.
        if (!data.open && data.type !== 'backdropClick') {
          onDismiss();
        }
      }}
    >
      <DialogSurface
        className={layout.surface}
        // Keeps focus in the dialog, where Escape is heard.
        backdrop={{onMouseDown: (event) => event.preventDefault()}}
      >
        <DialogBody className={layout.body}>
          <DialogTitle className={layout.title}>{title}</DialogTitle>
          <DialogContent>{children}</DialogContent>
          <DialogActions>
            {isStayMain ? goOn : stay}
            {isStayMain ? stay : goOn}
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
