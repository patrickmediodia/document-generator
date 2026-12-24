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
import type {ReactElement, Ref} from 'react';

import type {Recovery, ResultMessage} from './result-message';
import {ResultText} from './result-text';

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
  ref: Ref<HTMLDivElement>;
  result: ResultMessage;
  onDismiss: () => void;
  onRecover: (recovery: Recovery) => void;
  /** Called after "Show all", which removes the button that had focus. */
  onShowAll: () => void;
}

export function ResultBar({
  ref,
  result,
  onDismiss,
  onRecover,
  onShowAll,
}: ResultBarProps): ReactElement {
  const styles = useStyles();
  const [showsAll, setShowsAll] = useState(false);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const barRef = useMergedRefs(ref);
  const intent = hasNotices(result) ? 'warning' : intents[result.kind];
  const hidesNotices =
    result.kind === 'uploaded' &&
    result.notices.length > shownNotices &&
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
          result={result}
          noticeLimit={showsAll ? Infinity : shownNotices}
        />
      </MessageBarBody>
      <MessageBarActions
        containerAction={
          <Button
            appearance="transparent"
            icon={<DismissRegular />}
            aria-label="Dismiss"
            onClick={onDismiss}
          />
        }
      >
        {result.kind === 'uploadFailed' && (
          <Button onClick={() => onRecover(result.recovery)}>
            {recoveryLabel(result.recovery)}
          </Button>
        )}
        {hidesNotices && (
          <Button
            onClick={() => {
              setShowsAll(true);
              onShowAll();
            }}
          >
            {`Show all ${result.notices.length} items`}
          </Button>
        )}
      </MessageBarActions>
    </MessageBar>
  );
}
