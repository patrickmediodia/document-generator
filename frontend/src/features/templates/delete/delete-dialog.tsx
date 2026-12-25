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

import type {TemplateSummary} from '../template-answers';
import {useDelete} from './use-delete';

const useStyles = makeStyles({
  // On a short screen the whole dialog scrolls, so a long title cannot push the
  // buttons out of reach.
  surface: {overflowY: 'auto'},
  body: {maxHeight: 'none'},
  title: {overflowWrap: 'anywhere'},
  failure: {marginBlockStart: tokens.spacingVerticalM},
});

/** On a short screen, shows a new failure with the buttons under it. */
function bringIntoView(element: HTMLElement | null) {
  element?.scrollIntoView({block: 'center'});
}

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
      <DialogSurface className={styles.surface}>
        <DialogBody className={styles.body}>
          <DialogTitle className={styles.title}>
            {`Delete "${template.name}"?`}
          </DialogTitle>
          <DialogContent>
            {
              "You can't undo this. The Word file you uploaded it from isn't affected."
            }
            {failure !== undefined && (
              <div ref={bringIntoView} className={styles.failure}>
                <MessageBar intent="error" layout="multiline">
                  <MessageBarBody>
                    <MessageBarTitle>
                      {"Couldn't delete the template."}{' '}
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
              {isDeleting ? 'Deleting…' : 'Delete'}
            </Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
