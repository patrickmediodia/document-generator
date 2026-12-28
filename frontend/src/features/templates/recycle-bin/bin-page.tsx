/* The recycle bin's page: restore templates, or delete them for good. */
import {
  Body1,
  Button,
  makeStyles,
  tokens,
  typographyStyles,
  useMergedRefs,
} from '@fluentui/react-components';
import {ArrowLeftRegular} from '@fluentui/react-icons';
import {useCallback, useEffect, useRef, useState} from 'react';
import type {ReactElement, RefObject} from 'react';

import {appName} from '@/app-name.json';
import {belowLarge, belowSmall} from '@/components/breakpoints';
import {keepsFocusThroughSeries} from '@/components/repeated-presses';
import {galleryAddress} from '@/lib/addresses';

import {BinContents} from './bin-contents';
import {listDeleted} from './bin-api';
import type {DeletedTemplate} from './bin-api';
import {binKey, useBinCache} from './bin-cache';
import {nameId} from './bin-name-id';
import {PurgeDialog} from './purge-dialog';
import {useRestore} from '../restore/use-restore';
import {ResultBar} from '../results/result-bar';
import {useResult} from '../results/use-result';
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

export function BinPage(): ReactElement {
  const styles = useStyles();
  const {result, show, clear} = useResult();
  const resultRef = useRef<HTMLDivElement>(null);
  const [doomed, setDoomed] = useState<DeletedTemplate>();
  const isCovered = doomed !== undefined;
  const bin = useServerList({queryKey: binKey, load: listDeleted, isCovered});
  const {templates} = bin;
  const cache = useBinCache();
  const {headingRef, removeRow} = useRemoval(cache.remove, resultRef);
  function remove(templateId: string) {
    removeRow(templates, templateId);
  }
  const restoring = useRestore({
    onRestored: ({summary}) => remove(summary.id),
    onPurged: remove,
    onFailed: cache.refresh,
    show,
  });
  const restore = useStable(restoring.restore);
  useKeptFocus(bin.answer, isCovered, headingRef);
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const titleRef = useMergedRefs(headingRef);

  useEffect(() => {
    const before = document.title;
    document.title = `Recycle bin - ${appName}`;
    window.scrollTo({top: 0});
    headingRef.current?.focus();
    return () => {
      document.title = before;
    };
  }, [headingRef]);

  /** Ends the question, which has led to this message. */
  function answered(kind: 'removedForGood' | 'leftBin') {
    if (doomed) {
      setDoomed(undefined);
      remove(doomed.id);
      show({kind, name: doomed.name});
    }
  }

  return (
    <main className={styles.page} {...keepsFocusThroughSeries}>
      <Button
        as="a"
        className={styles.back}
        appearance="transparent"
        icon={<ArrowLeftRegular />}
        href={galleryAddress}
      >
        Templates
      </Button>
      <h1 ref={titleRef} tabIndex={-1} className={styles.heading}>
        Recycle bin
      </h1>
      <Body1>
        Deleted templates stay here for 30 days and can be restored. They still
        take up space. Everyone who uses the app can restore them or delete them
        for good.
      </Body1>
      {result && (
        <div className={styles.message}>
          <ResultBar
            // A new element for every message, so that each one is announced.
            key={result.id}
            message={result.message}
            refs={{resultRef, headingRef, dismissRef: headingRef}}
            pending={restoring.restoring}
            onClear={clear}
            onRestore={restoring.restore}
          />
        </div>
      )}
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
            cache.refresh();
          }}
          onPurged={() => answered('removedForGood')}
          onLeftBin={() => {
            answered('leftBin');
            cache.refresh();
          }}
        />
      )}
    </main>
  );
}
