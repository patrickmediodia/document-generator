/* Lists the fields that would be empty, before a download. */
import {Card, makeStyles} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {FormField} from '../form-template';
import {ConfirmDialog} from './confirm-dialog';

const useStyles = makeStyles({
  list: {
    display: 'block',
    maxHeight: '240px',
    overflowY: 'auto',
    overflowWrap: 'anywhere',
  },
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
    >
      These will be empty in the document:
      {/* A Card takes focus, so a long list can be scrolled by keyboard. */}
      <Card
        appearance="subtle"
        focusMode="tab-only"
        className={styles.list}
        role="group"
        aria-label="Blank fields"
      >
        <ul>
          {fields.map((field) => (
            <li key={field.id}>{field.label}</li>
          ))}
        </ul>
      </Card>
    </ConfirmDialog>
  );
}
