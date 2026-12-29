/* Asks before a template in the recycle bin is deleted for good. */
import {
  Button,
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogSurface,
  DialogTitle,
  makeStyles,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {useRef} from 'react';
import {MessageArea} from '@/components/message-area';
import type {ReactElement} from 'react';

import type {DeletedTemplate} from '@/api/types.gen';
import {isolated} from '@/lib/isolate-name';
import {useDialogStyles} from '@/components/dialog-styles';

import {countsOncePerPress} from '@/components/repeated-presses';

import {usePurge} from './use-purge';

const useStyles = makeStyles({
  failure: {marginBlockStart: tokens.spacingVerticalM},
});

interface PurgeDialogProps {
  template: DeletedTemplate;
  onCancel: () => void;
  onDenied: (reason: string) => void;
  onPurged: () => void;
  /** The bin no longer has it. */
  onLeftBin: () => void;
}

/** Asks before deleting for good, and keeps recoverable failures in the dialog. */
export function PurgeDialog({
  template,
  onCancel,
  onDenied,
  onPurged,
  onLeftBin,
}: PurgeDialogProps): ReactElement {
  const styles = useStyles();
  const layout = useDialogStyles();
  const confirmRef = useRef<HTMLButtonElement>(null);
  const {isDeleting, failure, confirm, dismiss, id} = usePurge(template.id, {
    onDenied,
    onPurged,
    onLeftBin,
  });

  return (
    <Dialog
      open
      modalType="alert"
      onOpenChange={(_event, data) => {
        if (!data.open && !isDeleting) {
          onCancel();
        }
      }}
    >
      <DialogSurface className={layout.surface} {...countsOncePerPress}>
        <DialogBody className={layout.body}>
          <DialogTitle className={layout.title}>
            {`Delete "${isolated(template.name)}" for good?`}
          </DialogTitle>
          <DialogContent>
            {
              "Nobody can bring it back. The Word file on your computer isn't affected."
            }
            <MessageArea
              className={styles.failure}
              scroll="center"
              id={id}
              message={
                failure === undefined
                  ? undefined
                  : {
                      intent: 'error',
                      title: "Couldn't delete the template for good.",
                      text: failure,
                    }
              }
              onDismiss={() => {
                confirmRef.current?.focus();
                dismiss();
              }}
            />
          </DialogContent>
          <DialogActions>
            <Button disabledFocusable={isDeleting} onClick={onCancel}>
              Cancel
            </Button>
            <Button
              ref={useMergedRefs(confirmRef)}
              appearance="primary"
              disabledFocusable={isDeleting}
              onClick={confirm}
            >
              {isDeleting ? 'Deleting…' : 'Delete for good'}
            </Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
