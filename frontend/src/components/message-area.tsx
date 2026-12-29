/* Shows and announces the latest message, keeping focus through replacement. */
import {
  Button,
  makeStyles,
  mergeClasses,
  MessageBar,
  MessageBarActions,
  MessageBarBody,
  MessageBarGroup,
  MessageBarTitle,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {DismissRegular} from '@fluentui/react-icons';
import {
  useCallback,
  useEffectEvent,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from 'react';
import type {ReactElement, RefObject} from 'react';

import {AppButton} from './app-links';
import {belowSmall} from './breakpoints';
import type {Message} from './message';
import {countsOncePerPress} from './repeated-presses';

const useStyles = makeStyles({
  group: {':empty': {display: 'none'}},
  // Fluent measures the unwrapped line before it can move the buttons.
  bar: {overflowX: 'clip'},
  body: {overflowWrap: 'anywhere'},
  list: {
    marginBlock: tokens.spacingVerticalXS,
    paddingInlineStart: tokens.spacingHorizontalXL,
  },
});

function smallScreen() {
  return window.matchMedia(belowSmall.slice('@media '.length));
}
function subscribe(update: () => void) {
  const query = smallScreen();
  query.addEventListener('change', update);
  return () => query.removeEventListener('change', update);
}

interface Props<Action> {
  id: number;
  message: Message<Action> | undefined;
  className?: string;
  resultRef?: RefObject<HTMLDivElement | null>;
  fallbackRef?: RefObject<HTMLElement | null>;
  scroll?: ScrollLogicalPosition;
  onDismiss: () => void;
  disableDismiss?: boolean;
  isBusy?: (action: Action) => boolean;
  onAction?: (action: Action) => void;
}

function useMessageFocus<Action>({
  id,
  message,
  resultRef,
  fallbackRef,
  scroll,
}: Props<Action>) {
  const ref = useRef<HTMLDivElement>(null);
  const hadFocusRef = useRef(false);
  const track = useCallback((bar: HTMLDivElement | null) => {
    if (!bar) {
      hadFocusRef.current =
        ref.current?.contains(document.activeElement) === true;
    }
  }, []);
  const focus = useEffectEvent(() => {
    const bar = ref.current;
    if (!message || !bar) {
      return;
    }
    if (hadFocusRef.current) {
      bar.focus();
    } else if (document.activeElement === document.body) {
      (fallbackRef ?? ref).current?.focus();
    }
    if (scroll !== undefined) {
      bar.scrollIntoView({block: scroll});
    }
  });
  useLayoutEffect(() => {
    focus();
  }, [id]);
  const visible = message !== undefined;
  useLayoutEffect(() => {
    if (!visible && ref.current?.contains(document.activeElement) === true) {
      fallbackRef?.current?.focus();
    }
  }, [visible, fallbackRef]);
  return {barRef: useMergedRefs(track, ref, resultRef), ref};
}

function actionButtons<Action>({message, isBusy, onAction}: Props<Action>) {
  return (
    message?.actions?.map(({label, isPrimary, ...action}) => {
      const appearance = isPrimary === true ? 'primary' : 'secondary';
      return 'link' in action ? (
        <AppButton key={label} appearance={appearance} {...action.link}>
          {label}
        </AppButton>
      ) : (
        <Button
          key={label}
          appearance={appearance}
          disabledFocusable={isBusy?.(action.does) ?? false}
          onClick={() => onAction?.(action.does)}
        >
          {label}
        </Button>
      );
    }) ?? []
  );
}

function visibleLists(lists: NonNullable<Message['lists']>, limit: number) {
  const visible = [];
  let left = limit;
  for (const {title, items} of lists) {
    const shown = items.slice(0, left);
    if (shown.length > 0) {
      visible.push({
        title,
        items: shown.map((item, index) => ({item, key: String(index)})),
      });
      left -= shown.length;
    }
  }
  return visible;
}
function useContents<Action>(
  props: Props<Action>,
  ref: RefObject<HTMLDivElement | null>,
) {
  const {id, message} = props;
  const limit = 3;
  const [expanded, setExpanded] = useState<number>();
  const lists = message?.lists ?? [];
  const count = lists.reduce((sum, list) => sum + list.items.length, 0);
  const showMore = count > limit && expanded !== id;
  const buttons = actionButtons(props);
  if (showMore) {
    buttons.push(
      <Button
        key="more"
        onClick={() => {
          setExpanded(id);
          ref.current?.focus();
        }}
      >{`Show all ${count} items`}</Button>,
    );
  }
  return {
    lists: visibleLists(lists, showMore ? limit : count),
    buttons: buttons.length > 0 ? buttons : undefined,
  };
}

export function MessageArea<Action>(props: Props<Action>): ReactElement {
  const {id, message, className, onDismiss, disableDismiss} = props;
  const styles = useStyles();
  const {barRef, ref} = useMessageFocus(props);
  const narrow = useSyncExternalStore(subscribe, () => smallScreen().matches);
  const {lists, buttons} = useContents(props, ref);
  return (
    <MessageBarGroup
      key={id}
      className={mergeClasses(styles.group, className)}
      inert={!message}
    >
      {message ? (
        <MessageBar
          key={id}
          ref={barRef}
          className={styles.bar}
          tabIndex={-1}
          intent={message.intent}
          layout={narrow || lists.length > 0 ? 'multiline' : 'auto'}
          {...(message.intent === 'success' && {politeness: 'polite'})}
          {...countsOncePerPress}
        >
          <MessageBarBody className={styles.body}>
            <MessageBarTitle>{message.title} </MessageBarTitle>
            {message.text !== undefined && <span>{message.text}</span>}
            {lists.map(({title, items}) => (
              <div key={title}>
                {` ${title}`}
                <ul className={styles.list}>
                  {items.map(({item, key}) => (
                    <li key={key}>{item}</li>
                  ))}
                </ul>
              </div>
            ))}
          </MessageBarBody>
          <MessageBarActions
            containerAction={
              <Button
                appearance="transparent"
                icon={<DismissRegular />}
                aria-label="Dismiss"
                disabledFocusable={disableDismiss ?? false}
                onClick={onDismiss}
              />
            }
          >
            {buttons?.flatMap((button, index) =>
              index === 0 ? [button] : [' ', button],
            )}
          </MessageBarActions>
        </MessageBar>
      ) : (
        []
      )}
    </MessageBarGroup>
  );
}
