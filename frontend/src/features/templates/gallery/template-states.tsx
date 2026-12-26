/* What the page shows when it has no cards to show. */
import type {ReactElement} from 'react';
import {Button} from '@fluentui/react-components';
import {
  DocumentAddRegular,
  PlugDisconnectedRegular,
  SearchRegular,
} from '@fluentui/react-icons';

import {appName} from '@/app-name.json';
import {CenteredState} from '@/components/centered-state';

export function EmptyLibrary(): ReactElement {
  return (
    <CenteredState
      icon={<DocumentAddRegular />}
      title="Add your first template"
    >
      Select Upload, or drag a Word file (.docx or .dotx) onto this page.{' '}
      {appName} finds the fields for you.
    </CenteredState>
  );
}

interface LoadFailedProps {
  reason: string | undefined;
  onRetry: () => void;
}

export function LoadFailed({reason, onRetry}: LoadFailedProps): ReactElement {
  return (
    <CenteredState
      role="alert"
      icon={<PlugDisconnectedRegular />}
      title="Couldn't load your templates"
      action={
        <Button appearance="primary" onClick={onRetry}>
          Try again
        </Button>
      }
    >
      {reason ?? 'Check that the app is running, then try again.'}
    </CenteredState>
  );
}

interface NoMatchesProps {
  search: string;
  onClear: () => void;
}

export function NoMatches({search, onClear}: NoMatchesProps): ReactElement {
  return (
    <CenteredState
      icon={<SearchRegular />}
      title={`No templates match "${search.trim()}"`}
      action={<Button onClick={onClear}>Clear search</Button>}
    >
      Check the spelling or try a different name.
    </CenteredState>
  );
}
