/* The gallery's page: what it shows, and what connects its parts. */
import {makeStyles, tokens} from '@fluentui/react-components';
import {useMemo, useRef} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';
import {keepsFocusThroughSeries} from '@/components/repeated-presses';

import {CardMovement} from './card-movement';
import {DropOverlay} from '../upload/drop-overlay';
import {GalleryToolbar} from './gallery-toolbar';
import {GalleryMessages} from '../messages/gallery-messages';
import {searchTemplates} from './search-templates';
import {TemplateCollection} from './template-collection';
import {TemplateCount} from './template-count';
import {TemplateDialogs} from './template-dialogs';
import {TemplateSearch} from './template-search';
import {TemplateView} from './template-view';
import {UploadButton} from '../upload/upload-button';
import {useFocusFromBin, useReturnedFocus} from './focus-returned-card';
import {useGallerySession} from '../gallery-context';
import {useGalleryActions} from './use-gallery-actions';
import {useGalleryRefs} from './use-gallery-refs';
import {useKeptFocus} from '../use-kept-focus';
import {useFileDrop} from '../upload/use-file-drop';
import {useTemplateDialogs} from './use-template-dialogs';
import {galleryQuery} from '../template-lists';
import {useServerList} from '../use-server-list';
import {useThumbnailQueue} from './thumbnail-queue';
import {useViewEntrance} from './use-view-entrance';

const useStyles = makeStyles({
  page: {
    // Holds the picture of a card that fades away.
    position: 'relative',
    boxSizing: 'border-box',
    // 1280 px of content between the side paddings.
    maxWidth: '1344px',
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
});

interface GalleryPageProps {
  /** False while a form covers the gallery. */
  isShown: boolean;
  /** The template whose form the person has just left. */
  returnedFrom: string | undefined;
}

export function GalleryPage({
  isShown,
  returnedFrom,
}: GalleryPageProps): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const pageRef = useRef<HTMLElement>(null);
  const {headingRef, uploadButtonRef, fileInputRef, searchRef, moreButtonRef} =
    refs;
  const {view, search, setSearch, fromBin, messages} = useGallerySession();
  const dialogs = useTemplateDialogs(!isShown, headingRef);
  const isCovered = !isShown || dialogs.selection !== undefined;
  const {list, templates, arrivedAt, isSettled, reload} = useServerList({
    query: galleryQuery,
    isCovered,
  });
  useFocusFromBin(fromBin, moreButtonRef);
  useReturnedFocus({isShown, isSettled}, returnedFrom, headingRef);
  useKeptFocus(arrivedAt, isCovered, headingRef);
  const {upload, deleting, onDelete, onAction, pending} = useGalleryActions(
    refs,
    () => setSearch(''),
  );
  const takesDrops =
    !isCovered && list.status === 'ready' && upload.fileName === undefined;
  const invitesDrop = useFileDrop(takesDrops, upload.start);
  const matches = useMemo(
    () => searchTemplates(templates, search),
    [templates, search],
  );
  useThumbnailQueue(isShown, matches);
  useViewEntrance(pageRef, {
    view,
    isCovered,
    matches,
    messageId: messages.id,
  });

  return (
    <main ref={pageRef} className={styles.page} {...keepsFocusThroughSeries}>
      <GalleryToolbar headingRef={headingRef} moreButtonRef={moreButtonRef}>
        {templates.length > 0 && (
          <TemplateSearch ref={searchRef} value={search} onChange={setSearch} />
        )}
        <UploadButton
          ref={uploadButtonRef}
          inputRef={fileInputRef}
          disabled={list.status !== 'ready'}
          busy={upload.fileName !== undefined}
          onOpen={refs.chooseFile}
          onChoose={upload.start}
        />
        <TemplateView />
      </GalleryToolbar>
      <GalleryMessages
        templates={templates}
        uploadingFile={upload.fileName}
        refs={refs}
        result={messages}
        pending={pending}
        onAction={onAction}
      />
      <TemplateCount
        shown={matches.length}
        total={templates.length}
        isSearching={search.trim() !== ''}
      />
      <TemplateCollection
        view={view}
        list={list}
        matches={matches}
        search={search}
        onClearSearch={() => {
          setSearch('');
          searchRef.current?.focus();
        }}
        onRetry={() => {
          headingRef.current?.focus();
          reload();
        }}
        marked={{id: messages.message?.card, ref: refs.markedCardRef}}
        deleting={deleting}
        onDelete={onDelete}
        onShowFingerprint={dialogs.showFingerprint}
        onPreview={dialogs.showPreview}
      />
      {invitesDrop && <DropOverlay />}
      <TemplateDialogs {...dialogs} />
      {/* Last, so that the message is on the page when the cards move. */}
      <CardMovement
        key={view}
        result={messages}
        pageRef={pageRef}
        messageRef={refs.resultRef}
      />
    </main>
  );
}
