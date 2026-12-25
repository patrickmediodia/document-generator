import {
  Button,
  makeStyles,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {resultAction} from './result-action';
import type {ResultHandlers} from './result-action';
import {noticesOf} from './result-message';
import type {ResultMessage} from './result-message';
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
  alreadyStored: 'info',
  inLibrary: 'success',
  gone: 'warning',
  inRecycleBin: 'info',
  uploadFailed: 'error',
  deleted: 'success',
} as const;

interface ResultBarProps extends ResultHandlers {
  refs: GalleryRefs;
  message: ResultMessage;
  onClear: () => void;
}

/** Shows the latest result, and does what the person picks to do about it. */
export function ResultBar({
  refs: {resultRef, uploadButtonRef, headingRef, searchRef},
  message,
  onClear,
  onUpload,
  ...handlers
}: ResultBarProps): ReactElement {
  const styles = useStyles();
  const [showsAll, setShowsAll] = useState(false);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const barRef = useMergedRefs(resultRef);
  const action = resultAction(message);
  const fallbackRef = {
    uploaded: searchRef,
    alreadyStored: searchRef,
    inLibrary: searchRef,
    uploadFailed: searchRef,
    gone: resultRef,
    inRecycleBin: searchRef,
    deleted: headingRef,
  }[message.kind];

  // The redraw that shows this message can remove the control that had focus.
  useEffect(() => {
    if (document.activeElement === document.body) {
      fallbackRef.current?.focus();
    }
  }, [fallbackRef]);

  function upload(file: Upload, unanswered: boolean) {
    // This message goes away, so focus cannot stay in it.
    headingRef.current?.focus();
    onUpload(file, unanswered);
  }

  const noticeCount = noticesOf(message).length;
  const intent = noticeCount > 0 ? 'warning' : intents[message.kind];
  const hidesNotices = noticeCount > shownNotices && !showsAll;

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
        {action && (
          <Button onClick={() => action.run({...handlers, onUpload: upload})}>
            {action.label}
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
            {`Show all ${noticeCount} items`}
          </Button>
        )}
      </MessageBarActions>
    </MessageBar>
  );
}
