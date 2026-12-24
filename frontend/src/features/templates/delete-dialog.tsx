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

import type {TemplateSummary} from './template-answers';
import {useDelete} from './use-delete';

const useStyles = makeStyles({
  title: {overflowWrap: 'anywhere'},
  failure: {marginBlockStart: tokens.spacingVerticalM},
});

interface DeleteDialogProps {
  template: TemplateSummary;
  onCancel: () => void;
  onDeleted: (template: TemplateSummary) => void;
}

/** Asks before deleting, and stays open until the template is gone. */
export function DeleteDialog({
  template,
  onCancel,
  onDeleted,
}: DeleteDialogProps): ReactElement {
  const styles = useStyles();
  const {isDeleting, failure, confirm} = useDelete(template.id, () =>
    onDeleted(template),
  );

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
      <DialogSurface>
        <DialogBody>
          <DialogTitle className={styles.title}>
            {`Delete "${template.name}"?`}
          </DialogTitle>
          <DialogContent>
            {
              "You can't undo this. The Word file you uploaded it from isn't affected."
            }
            {failure !== undefined && (
              <MessageBar
                className={styles.failure}
                intent="error"
                layout="multiline"
              >
                <MessageBarBody>
                  <MessageBarTitle>
                    {"Couldn't delete the template."}{' '}
                  </MessageBarTitle>
                  {failure}
                </MessageBarBody>
              </MessageBar>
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
              {isDeleting ? 'Deleting…' : 'Delete'}
            </Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
