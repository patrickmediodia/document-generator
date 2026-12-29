/* Shows a page about the failure when the app cannot draw. */
import {Button, makeStyles, tokens} from '@fluentui/react-components';
import {ErrorCircleRegular} from '@fluentui/react-icons';
import {Component} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {CenteredState} from '@/components/centered-state';

const useStyles = makeStyles({
  page: {
    minHeight: '100dvh',
    display: 'flex',
    flexDirection: 'column',
    paddingInline: tokens.spacingHorizontalL,
    backgroundColor: tokens.colorNeutralBackground2,
  },
});

export function ErrorPage(): ReactElement {
  const styles = useStyles();

  return (
    <main className={styles.page}>
      <CenteredState
        role="alert"
        icon={<ErrorCircleRegular />}
        title="Something went wrong"
        action={
          <Button appearance="primary" onClick={() => window.location.reload()}>
            Reload
          </Button>
        }
      >
        Your templates are safe. Reload the page to continue.
      </CenteredState>
    </main>
  );
}

interface ErrorBoundaryProps {
  children: ReactNode;
}

/**
 * Shows the error page instead of a blank one when rendering crashes. React
 * writes the error to the console.
 */
export class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  {crashed: boolean}
> {
  override state = {crashed: false};

  static getDerivedStateFromError(): {crashed: boolean} {
    return {crashed: true};
  }

  override render(): ReactNode {
    return this.state.crashed ? <ErrorPage /> : this.props.children;
  }
}
