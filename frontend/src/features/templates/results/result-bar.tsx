/* The message bar about the last thing done, with its buttons. */
import {
  Button,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {useEffect, useState} from 'react';
import type {ReactElement, RefObject} from 'react';

import {useMessageStyles} from '@/components/message-styles';
import {countsOncePerPress} from '@/components/repeated-presses';

import {resultActions} from './result-action';
import type {ResultHandlers} from './result-action';
import {noticesOf} from './result-message';
import type {ResultMessage} from './result-message';
import {ResultText} from './result-text';
import type {Upload} from '../templates-api';

const shownNotices = 3;

const intents = {
  uploaded: 'success',
  alreadyStored: 'info',
  inLibrary: 'success',
  gone: 'warning',
  inRecycleBin: 'info',
  uploadFailed: 'error',
  binned: 'success',
  restored: 'success',
  purged: 'warning',
  removedForGood: 'success',
  leftBin: 'warning',
  actionFailed: 'error',
} as const;

/** The file may have been replaced by the template that has its name. */
function intentOf(message: ResultMessage) {
  if (noticesOf(message).length > 0) {
    return 'warning';
  }
  return message.kind === 'inRecycleBin' && message.sameName
    ? 'warning'
    : intents[message.kind];
}

/** Where focus goes from a message and its page. */
interface ResultRefs {
  resultRef: RefObject<HTMLDivElement | null>;
  headingRef: RefObject<HTMLHeadingElement | null>;
  /** Takes focus when the message is dismissed. */
  dismissRef: RefObject<HTMLElement | null>;
  /** Takes focus if this kind of message removed the control that had it. */
  fallbackRef?: RefObject<HTMLElement | null> | undefined;
}

/** A page leaves out the handlers of buttons that its messages never offer. */
interface ResultBarProps extends Partial<ResultHandlers> {
  refs: ResultRefs;
  message: ResultMessage;
  /** The templates that a request is running for. */
  pending: ReadonlySet<string>;
  onClear: () => void;
}

/** Shows the latest result, and does what the person picks to do about it. */
export function ResultBar({
  refs: {resultRef, headingRef, dismissRef, fallbackRef = resultRef},
  message,
  pending,
  onClear,
  onUpload,
  ...handlers
}: ResultBarProps): ReactElement {
  const styles = useMessageStyles();
  const [showsAll, setShowsAll] = useState(false);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const barRef = useMergedRefs(resultRef);

  // A new message answers what the person did, so it is brought into view. The
  // redraw that shows it can also remove the control that had focus.
  useEffect(() => {
    if (document.activeElement === document.body) {
      fallbackRef.current?.focus();
    }
    resultRef.current?.scrollIntoView({block: 'nearest'});
  }, [fallbackRef, resultRef]);

  function upload(file: Upload, unanswered: boolean) {
    // This message goes away, so focus cannot stay in it.
    headingRef.current?.focus();
    onUpload?.(file, unanswered);
  }

  const noticeCount = noticesOf(message).length;
  const intent = intentOf(message);
  const hidesNotices = noticeCount > shownNotices && !showsAll;

  return (
    <MessageBar
      ref={barRef}
      tabIndex={-1}
      layout="multiline"
      intent={intent}
      politeness={intent === 'error' ? 'assertive' : 'polite'}
      {...countsOncePerPress}
    >
      <MessageBarBody className={styles.body}>
        <ResultText
          result={message}
          noticeLimit={showsAll ? Infinity : shownNotices}
        />
      </MessageBarBody>
      {/* Its own, ahead of "Dismiss", so that Tab reaches these first. */}
      <MessageBarActions>
        {resultActions(message).map(({label, templateId, run}) => (
          <Button
            key={label}
            disabledFocusable={
              templateId !== undefined && pending.has(templateId)
            }
            onClick={() => run({...handlers, onUpload: upload})}
          >
            {label}
          </Button>
        ))}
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
      <MessageBarActions
        containerAction={
          <Button
            appearance="transparent"
            icon={<DismissRegular />}
            aria-label="Dismiss"
            onClick={() => {
              dismissRef.current?.focus();
              onClear();
            }}
          />
        }
      />
    </MessageBar>
  );
}
