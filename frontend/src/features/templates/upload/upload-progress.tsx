/* Shows that a file is being uploaded and checked. */
import {Field, makeStyles, ProgressBar} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {progressText} from './use-upload';

const useStyles = makeStyles({
  // A long file name has no space to wrap at.
  label: {overflowWrap: 'anywhere', minWidth: 0},
});

export function UploadProgress({fileName}: {fileName: string}): ReactElement {
  const styles = useStyles();

  return (
    <Field
      label={{children: `Uploading ${fileName}`, className: styles.label}}
      validationState="none"
      validationMessage={progressText}
    >
      {/* No value: how long the check takes is not known. */}
      <ProgressBar />
    </Field>
  );
}
