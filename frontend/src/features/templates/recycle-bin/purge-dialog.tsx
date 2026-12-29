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
  MessageBar,
  MessageBarBody,
  MessageBarTitle,
  tokens,
} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {DeletedTemplate} from '@/api/types.gen';
import {isolated} from '@/lib/isolate-name';
import {useDialogStyles} from '@/components/dialog-styles';

import {countsOncePerPress} from '@/components/repeated-presses';

import {usePurge} from './use-purge';

const useStyles = makeStyles({
  failure: {marginBlockStart: tokens.spacingVerticalM},
});

/** On a short screen, shows a new failure with the buttons under it. */
function bringIntoView(element: HTMLElement | null) {
  element?.scrollIntoView({block: 'center'});
}

interface PurgeDialogProps {
  template: DeletedTemplate;
  onCancel: () => void;
  onPurged: () => void;
  /** The bin no longer has it. */
  onLeftBin: () => void;
}

/** Asks before deleting for good, and stays open until that has happened. */
export function PurgeDialog({
  template,
  onCancel,
  onPurged,
  onLeftBin,
}: PurgeDialogProps): ReactElement {
  const styles = useStyles();
  const layout = useDialogStyles();
  const {isDeleting, failure, confirm} = usePurge(template.id, {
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
            {failure !== undefined && (
              <div ref={bringIntoView} className={styles.failure}>
                <MessageBar intent="error" layout="multiline">
                  <MessageBarBody>
                    <MessageBarTitle>
                      {"Couldn't delete the template for good."}{' '}
                    </MessageBarTitle>
                    {failure}
                  </MessageBarBody>
                </MessageBar>
              </div>
            )}
          </DialogContent>
          <DialogActions>
            <Button disabledFocusable={isDeleting} onClick={onCancel}>
              Cancel
            </Button>
            <Button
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
