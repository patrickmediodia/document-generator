import {
  Button,
  makeStyles,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {useState} from 'react';
import type {ReactElement} from 'react';

import type {Recovery, ResultMessage} from './result-message';
import {ResultText} from './result-text';
import type {Upload} from '../templates-api';
import type {GalleryRefs} from '../use-gallery-refs';

const shownNotices = 3;

const useStyles = makeStyles({
  // A long file name has no space to wrap at.
  body: {overflowWrap: 'anywhere'},
});

const intents = {
  uploaded: 'success',
  uploadFailed: 'error',
  deleted: 'success',
} as const;

function hasNotices(result: ResultMessage) {
  return result.kind === 'uploaded' && result.notices.length > 0;
}

function recoveryLabel(recovery: Recovery) {
  if (recovery.action === 'choose') {
    return recovery.label;
  }
  return recovery.action === 'retry' ? 'Try again' : 'Refresh list';
}

interface ResultBarProps {
  refs: GalleryRefs;
  message: ResultMessage;
  onClear: () => void;
  onChooseFile: () => void;
  onRetryUpload: (upload: Upload) => void;
  onRefreshList: () => void;
}

/** Shows the latest result, and does what the person picks to do about it. */
export function ResultBar({
  refs: {resultRef, uploadButtonRef, headingRef},
  message,
  onClear,
  onChooseFile,
  onRetryUpload,
  onRefreshList,
}: ResultBarProps): ReactElement {
  const styles = useStyles();
  const [showsAll, setShowsAll] = useState(false);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const barRef = useMergedRefs(resultRef);

  function recover(recovery: Recovery) {
    if (recovery.action === 'choose') {
      onChooseFile();
    } else if (recovery.action === 'retry') {
      headingRef.current?.focus();
      onRetryUpload(recovery.upload);
    } else {
      onClear();
      onRefreshList();
    }
  }

  const intent = hasNotices(message) ? 'warning' : intents[message.kind];
  const hidesNotices =
    message.kind === 'uploaded' &&
    message.notices.length > shownNotices &&
    !showsAll;

  return (
    <MessageBar
      ref={barRef}
      tabIndex={-1}
      layout="multiline"
      intent={intent}
      politeness={intent === 'error' ? 'assertive' : 'polite'}
    >
      <MessageBarBody className={styles.body}>
        <ResultText
          result={message}
          noticeLimit={showsAll ? Infinity : shownNotices}
        />
      </MessageBarBody>
      <MessageBarActions
        containerAction={
          <Button
            appearance="transparent"
            icon={<DismissRegular />}
            aria-label="Dismiss"
            onClick={() => {
              uploadButtonRef.current?.focus();
              onClear();
            }}
          />
        }
      >
        {message.kind === 'uploadFailed' && (
          <Button onClick={() => recover(message.recovery)}>
            {recoveryLabel(message.recovery)}
          </Button>
        )}
        {hidesNotices && (
          <Button
            onClick={() => {
              setShowsAll(true);
              // This button goes away, so the message takes its focus.
              resultRef.current?.focus();
            }}
          >
            {`Show all ${message.notices.length} items`}
          </Button>
        )}
      </MessageBarActions>
    </MessageBar>
  );
}
