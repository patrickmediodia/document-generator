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
  useId,
  useMergedRefs,
} from '@fluentui/react-components';
import {useEffect, useRef} from 'react';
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

interface ConfirmDialogProps {
  title: string;
  /** What the question is about, which screen readers read with its title. */
  children: ReactNode;
  /** More to look through, which is not read along. */
  details?: ReactNode;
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
  details,
  stayLabel,
  goOnLabel,
  isStayMain = false,
  onStay,
  onGoOn,
  onDismiss,
}: ConfirmDialogProps): ReactElement {
  const layout = useDialogStyles();
  const descriptionId = useId('dialog-description');
  const stayRef = useRef<HTMLButtonElement>(null);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const mainRef = useMergedRefs(stayRef);

  // The dialog focuses its first button, which here goes on. This runs right
  // after it, so that no key is ever heard there.
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- this must run after the dialog's own effect, which focuses the first button
    if (isStayMain) {
      stayRef.current?.focus();
    }
  }, [isStayMain]);

  const stay = (
    <Button
      ref={isStayMain ? mainRef : takeFocus}
      appearance={isStayMain ? 'primary' : 'secondary'}
      onClick={onStay}
    >
      {stayLabel}
    </Button>
  );
  const goOn = (
    <Button
      appearance={isStayMain ? 'secondary' : 'primary'}
      // The second click of a double click lands wherever a button has come
      // up, and confirms nothing.
      onClick={(event) => {
        if (event.detail <= 1) {
          onGoOn();
        }
      }}
    >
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
        aria-describedby={descriptionId}
        // Nor does such a second click, where it lands on the dialog, move
        // focus off its button.
        onMouseDown={(event) => {
          if (event.detail > 1) {
            event.preventDefault();
          }
        }}
        // Keeps focus in the dialog, where Escape is heard.
        backdrop={{onMouseDown: (event) => event.preventDefault()}}
      >
        <DialogBody className={layout.body}>
          <DialogTitle className={layout.title}>{title}</DialogTitle>
          <DialogContent>
            <div id={descriptionId}>{children}</div>
            {details}
          </DialogContent>
          <DialogActions>
            {isStayMain ? goOn : stay}
            {isStayMain ? stay : goOn}
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
