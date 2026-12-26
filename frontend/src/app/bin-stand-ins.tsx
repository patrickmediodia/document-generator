/* What the form shows when the code about the recycle bin does not arrive. */
import {MessageBar, MessageBarBody} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {LoadFailed} from '@/features/form/form-states';

export function NoMessage(): ReactElement {
  return (
    <MessageBar intent="warning" layout="multiline">
      <MessageBarBody>
        This template was deleted. Copy any answers you need before you leave.
      </MessageBarBody>
    </MessageBar>
  );
}

/** Only a reload asks for the code again. */
export function NoState(): ReactElement {
  return (
    <LoadFailed reason={undefined} onRetry={() => window.location.reload()} />
  );
}
