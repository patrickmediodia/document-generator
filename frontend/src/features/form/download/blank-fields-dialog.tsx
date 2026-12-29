/* Lists the fields that would be empty, before a download. */
import {Card, makeStyles, tokens} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {FormField} from '../form-template';
import {ConfirmDialog} from '../confirm-dialog';

const useStyles = makeStyles({
  list: {
    display: 'block',
    padding: tokens.spacingVerticalXS,
    maxHeight: '240px',
    overflowY: 'auto',
    overflowWrap: 'anywhere',
  },
  items: {marginBlock: 0, paddingInlineStart: tokens.spacingHorizontalXL},
});

interface BlankFieldsDialogProps {
  fields: readonly FormField[];
  onKeepEditing: () => void;
  onDownload: () => void;
  onDismiss: () => void;
}

export function BlankFieldsDialog({
  fields,
  onKeepEditing,
  onDownload,
  onDismiss,
}: BlankFieldsDialogProps): ReactElement {
  const styles = useStyles();
  const count =
    fields.length === 1 ? '1 blank field' : `${fields.length} blank fields`;

  return (
    <ConfirmDialog
      title={`Download with ${count}?`}
      stayLabel="Keep editing"
      goOnLabel="Download"
      onStay={onKeepEditing}
      onGoOn={onDownload}
      onDismiss={onDismiss}
      details={
        // A Card takes focus, so a long list can be scrolled by keyboard.
        <Card
          appearance="subtle"
          focusMode="tab-only"
          className={styles.list}
          role="group"
          aria-label="Blank fields"
        >
          <ul className={styles.items}>
            {fields.map((field) => (
              <li key={field.id}>{field.label}</li>
            ))}
          </ul>
        </Card>
      }
    >
      These will be empty in the document:
    </ConfirmDialog>
  );
}
