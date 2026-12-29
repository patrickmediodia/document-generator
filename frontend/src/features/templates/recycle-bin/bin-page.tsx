/* The recycle bin's page: restore templates, or delete them for good. */
import {
  Body1,
  makeStyles,
  tokens,
  typographyStyles,
  useMergedRefs,
} from '@fluentui/react-components';
import {ArrowLeftRegular} from '@fluentui/react-icons';
import {use, useCallback, useEffect, useRef, useState} from 'react';
import type {ReactElement, RefObject} from 'react';

import type {DeletedTemplate} from '@/api/types.gen';
import {belowLarge, belowSmall} from '@/components/breakpoints';
import {keepsFocusThroughSeries} from '@/components/repeated-presses';
import {AppButton} from '@/components/app-links';

import {SignedInContext} from '../signed-in';
import {BinContents} from './bin-contents';
import {binQuery, useTemplateLists} from '../template-lists';
import {nameId} from './bin-name-id';
import {PurgeDialog} from './purge-dialog';
import {useRestore} from '../restore/use-restore';
import {MessageArea} from '@/components/message-area';
import {useLatestMessage} from '@/components/message';
import {denied, leftBin} from '../messages/describe-change';
import type {GalleryMessage, RestoreAction} from '../messages/gallery-message';
import {useGallerySession} from '../gallery-context';
import {useKeptFocus} from '../use-kept-focus';
import {useServerList} from '../use-server-list';

const useStyles = makeStyles({
  page: {
    boxSizing: 'border-box',
    maxWidth: '800px',
    width: '100%',
    marginInline: 'auto',
    flexGrow: 1,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalL,
    paddingInline: tokens.spacingHorizontalXXXL,
    paddingBlock: tokens.spacingVerticalXXL,
    [belowLarge]: {paddingInline: tokens.spacingHorizontalXXL},
    [belowSmall]: {
      paddingInline: tokens.spacingHorizontalL,
      paddingBlock: tokens.spacingVerticalL,
    },
  },
  back: {alignSelf: 'flex-start'},
  heading: {
    ...typographyStyles.title2,
    margin: 0,
    [belowSmall]: typographyStyles.title3,
  },
  // In a window with room for it, seen from anywhere in a long list.
  message: {
    '@media (min-height: 600px)': {position: 'sticky', top: 0, zIndex: 1},
  },
});

/** A row that is gone from the page, and the one that took its place. */
interface Removal {
  nextId: string | undefined;
}

/** Focuses that row's name or the heading, unless the person has moved on. */
function focusInPlace(
  {nextId}: Removal,
  message: HTMLDivElement | null,
  heading: HTMLHeadingElement | null,
): void {
  const {activeElement, body} = document;
  // The new message has taken focus if the row's button had it.
  if (activeElement !== body && activeElement !== message) {
    return;
  }
  const name =
    nextId === undefined ? null : document.getElementById(nameId(nextId));
  (name ?? heading)?.focus();
  // Where the message does not stay in view, it keeps focus.
  if (message && message.getBoundingClientRect().bottom < 0) {
    message.focus();
  }
}

/** Sends focus to the name that took the place of a removed row's. */
function useRemoval(
  remove: (templateId: string) => void,
  resultRef: RefObject<HTMLDivElement | null>,
) {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [removal, setRemoval] = useState<Removal>();

  // An effect, so that the page has let go of the row, and of a question about
  // it. A frame can come before that. A new object each time.
  useEffect(() => {
    // eslint-disable-next-line react-you-might-not-need-an-effect/no-event-handler -- only an effect runs after the page is drawn
    if (removal) {
      focusInPlace(removal, resultRef.current, headingRef.current);
    }
  }, [removal, resultRef]);

  function removeRow(templates: DeletedTemplate[], templateId: string) {
    const at = templates.findIndex(({id}) => id === templateId);
    const next = templates[at + 1] ?? templates[at - 1];
    remove(templateId);
    setRemoval({nextId: next?.id});
  }

  return {headingRef, removeRow};
}

/** The same function on every render, so that rows are not drawn anew. */
function useStable<Value>(call: (value: Value) => void) {
  const latestRef = useRef(call);
  useEffect(() => {
    latestRef.current = call;
  });
  return useCallback((value: Value) => latestRef.current(value), []);
}

function BinHelp(): ReactElement {
  return (
    <Body1>
      Deleted templates stay here for 30 days and can be restored. They still
      take up space.{' '}
      {use(SignedInContext)
        ? 'Anyone signed in can restore them. Only the uploader or an administrator can delete them for good.'
        : 'Everyone who uses the app can restore them or delete them for good.'}
    </Body1>
  );
}

export function BinPage(): ReactElement {
  const styles = useStyles();
  const {id, message, show, clear} =
    useLatestMessage<GalleryMessage<RestoreAction>>();
  const {messages} = useGallerySession();
  const resultRef = useRef<HTMLDivElement>(null);
  const [doomed, setDoomed] = useState<DeletedTemplate>();
  const isCovered = doomed !== undefined;
  const bin = useServerList({query: binQuery, isCovered});
  const {templates} = bin;
  if (
    doomed &&
    !templates.some((item) => item.id === doomed.id && item.may_delete)
  ) {
    setDoomed(undefined);
  }
  const lists = useTemplateLists();
  const {headingRef, removeRow} = useRemoval(lists.removeFromBin, resultRef);
  function remove(templateId: string) {
    removeRow(templates, templateId);
  }
  const restoring = useRestore({
    onRestored: ({summary}) => remove(summary.id),
    onPurged: remove,
    show,
  });
  const restore = useStable(restoring.restore);
  useKeptFocus(bin.arrivedAt, isCovered, headingRef);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const titleRef = useMergedRefs(headingRef);

  useEffect(() => {
    headingRef.current?.focus();
  }, [headingRef]);

  /** Ends the question, which has led to this message. */
  function answered(kind: 'removedForGood' | 'leftBin') {
    if (doomed) {
      setDoomed(undefined);
      messages.leftBin(doomed.id);
      remove(doomed.id);
      show(leftBin(doomed.name, kind === 'removedForGood'));
    }
  }

  return (
    <main className={styles.page} {...keepsFocusThroughSeries}>
      <AppButton
        className={styles.back}
        appearance="transparent"
        icon={<ArrowLeftRegular />}
        to="/"
      >
        Templates
      </AppButton>
      <h1 ref={titleRef} tabIndex={-1} className={styles.heading}>
        Recycle bin
      </h1>
      <BinHelp />
      <MessageArea
        className={styles.message}
        id={id}
        message={message}
        resultRef={resultRef}
        scroll="nearest"
        onDismiss={() => {
          headingRef.current?.focus();
          clear();
        }}
        onAction={({template}) => restoring.restore(template)}
        isBusy={({template}) => restoring.restoring.has(template.id)}
      />
      <BinContents
        list={bin.list}
        restoring={restoring.restoring}
        onRetry={() => {
          headingRef.current?.focus();
          bin.reload();
        }}
        onRestore={restore}
        onPurge={setDoomed}
      />
      {doomed && (
        <PurgeDialog
          template={doomed}
          onCancel={() => {
            setDoomed(undefined);
            // An attempt without an answer may have changed the bin.
            lists.refresh();
          }}
          onDenied={(reason) => {
            setDoomed(undefined);
            show(denied(doomed.name, reason));
          }}
          onPurged={() => answered('removedForGood')}
          onLeftBin={() => answered('leftBin')}
        />
      )}
    </main>
  );
}
