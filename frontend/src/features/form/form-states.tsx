/* What the form's drawer shows when it has no form to show. */
import {
  Button,
  DrawerBody,
  makeStyles,
  Skeleton,
  SkeletonItem,
  tokens,
} from '@fluentui/react-components';
import {
  DocumentDismissRegular,
  PlugDisconnectedRegular,
} from '@fluentui/react-icons';
import {useEffect, useRef} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {CenteredState} from '@/components/centered-state';
import {LoadingMessage} from '@/components/loading-message';
import {useLongWait} from '@/components/use-long-wait';
import {galleryAddress} from '@/lib/addresses';

import {DrawerTop} from './form-header';

const useStyles = makeStyles({
  body: {display: 'flex', flexDirection: 'column'},
  placeholders: {
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalM,
    marginTop: tokens.spacingVerticalM,
  },
});

interface StateFrameProps {
  title: string;
  children: ReactNode;
}

/** The title, which takes focus and names the drawer, over one state. */
export function StateFrame({title, children}: StateFrameProps): ReactElement {
  const styles = useStyles();
  const titleRef = useRef<HTMLHeadingElement>(null);

  // A state replaces the one before, with whatever had focus in it.
  useEffect(() => {
    titleRef.current?.focus();
  }, []);

  return (
    <>
      <DrawerTop title={title} headingRef={titleRef} />
      <DrawerBody className={styles.body}>{children}</DrawerBody>
    </>
  );
}

export function FormLoading(): ReactElement {
  const styles = useStyles();
  const showPlaceholders = useLongWait();

  return (
    <StateFrame title="Template">
      <LoadingMessage message="Loading template…" />
      {showPlaceholders && (
        <Skeleton
          className={styles.placeholders}
          aria-label="Loading template…"
        >
          <SkeletonItem size={32} />
          <SkeletonItem size={32} />
          <SkeletonItem size={32} />
        </Skeleton>
      )}
    </StateFrame>
  );
}

interface LoadFailedProps {
  reason: string | undefined;
  onRetry: () => void;
}

export function LoadFailed({reason, onRetry}: LoadFailedProps): ReactElement {
  return (
    <StateFrame title="Couldn't load this template">
      <CenteredState
        role="alert"
        icon={<PlugDisconnectedRegular />}
        action={
          <Button appearance="primary" onClick={onRetry}>
            Try again
          </Button>
        }
      >
        {reason ?? 'Check that the app is running, then try again.'}
      </CenteredState>
    </StateFrame>
  );
}

export function TemplateNotFound(): ReactElement {
  return (
    <StateFrame title="Template not found">
      <CenteredState
        role="alert"
        icon={<DocumentDismissRegular />}
        action={
          <Button as="a" appearance="primary" href={galleryAddress}>
            Back to templates
          </Button>
        }
      >
        It may have been deleted.
      </CenteredState>
    </StateFrame>
  );
}
