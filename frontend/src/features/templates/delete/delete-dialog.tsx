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

import {useDialogStyles} from '@/components/dialog-styles';

import type {TemplateSummary} from '../template-answers';
import {useDelete} from './use-delete';

const useStyles = makeStyles({
  failure: {marginBlockStart: tokens.spacingVerticalM},
});

/** On a short screen, shows a new failure with the buttons under it. */
function bringIntoView(element: HTMLElement | null) {
  element?.scrollIntoView({block: 'center'});
}

interface DeleteDialogProps {
  template: TemplateSummary;
  /** Its form has answers that have not been downloaded. */
  hasUnfinished: boolean;
  onCancel: () => void;
  onDeleted: (template: TemplateSummary) => void;
}

/** Asks before deleting, and stays open until the template is gone. */
export function DeleteDialog({
  template,
  hasUnfinished,
  onCancel,
  onDeleted,
}: DeleteDialogProps): ReactElement {
  const styles = useStyles();
  const layout = useDialogStyles();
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
      <DialogSurface className={layout.surface}>
        <DialogBody className={layout.body}>
          <DialogTitle className={layout.title}>
            {`Delete "${template.name}"?`}
          </DialogTitle>
          <DialogContent>
            {
              "It goes to the recycle bin, which removes it after 30 days. The Word file you uploaded it from isn't affected."
            }
            {hasUnfinished && ' Your unfinished answers will be lost too.'}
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
