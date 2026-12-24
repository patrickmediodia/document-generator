import {Field, ProgressBar} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {progressText} from './use-upload';

export function UploadProgress({fileName}: {fileName: string}): ReactElement {
  return (
    <Field
      label={`Uploading ${fileName}`}
      validationState="none"
      validationMessage={progressText}
    >
      {/* No value: how long the check takes is not known. */}
      <ProgressBar />
    </Field>
  );
}
