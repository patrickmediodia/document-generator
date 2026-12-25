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
import type {ReactElement, ReactNode, RefObject} from 'react';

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
  children: ReactNode;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

export function StateFrame({
  children,
  headingRef,
}: StateFrameProps): ReactElement {
  const styles = useStyles();
  const ownRef = useRef<HTMLHeadingElement>(null);
  const titleRef = headingRef ?? ownRef;

  // A state replaces the one before, with whatever had focus in it.
  useEffect(() => {
    titleRef.current?.focus();
  }, [titleRef]);

  return (
    <>
      <DrawerTop title="Template" headingRef={titleRef} />
      <DrawerBody className={styles.body}>{children}</DrawerBody>
    </>
  );
}

export function FormLoading(): ReactElement {
  const styles = useStyles();
  const showPlaceholders = useLongWait();

  return (
    <>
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
    </>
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
      title="Couldn't load this template"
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

export function TemplateNotFound(): ReactElement {
  return (
    <CenteredState
      role="alert"
      icon={<DocumentDismissRegular />}
      title="Template not found"
      action={
        <Button as="a" appearance="primary" href={galleryAddress}>
          Back to templates
        </Button>
      }
    >
      It may have been deleted.
    </CenteredState>
  );
}
