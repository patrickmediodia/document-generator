/* The gallery's page: what it shows, and what connects its parts. */
import {makeStyles, tokens} from '@fluentui/react-components';
import {useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';
import {keepsFocusThroughSeries} from '@/components/repeated-presses';

import {CardMovement} from './gallery/card-movement';
import {DropOverlay} from './upload/drop-overlay';
import {GalleryToolbar} from './gallery/gallery-toolbar';
import {GalleryMessages} from './results/gallery-messages';
import {markedId} from './results/result-message';
import {searchTemplates} from './gallery/search-templates';
import {TemplateCollection} from './gallery/template-collection';
import {TemplateCount} from './gallery/template-count';
import {TemplateDialogs} from './template-dialogs';
import {TemplateSearch} from './gallery/template-search';
import {UploadButton} from './upload/upload-button';
import {useFocusFromBin, useReturnedFocus} from './focus-returned-card';
import {useForgetBehindBin} from './results/use-result';
import {useGalleryActions} from './use-gallery-actions';
import {useGalleryRefs} from './use-gallery-refs';
import {useKeptFocus} from './use-kept-focus';
import {useFileDrop} from './upload/use-file-drop';
import {useTemplateDialogs} from './use-template-dialogs';
import {templateListKey, useTemplateCache} from './template-cache';
import {listTemplates} from './templates-api';
import {useServerList} from './use-server-list';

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
  /** A new number above 0 each time the person leaves the recycle bin. */
  binVisits?: number;
  /** True while the recycle bin shows in the gallery's place. */
  isBehindBin?: boolean;
}

export function GalleryPage({
  isShown,
  returnedFrom,
  binVisits = 0,
  isBehindBin,
}: GalleryPageProps): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const pageRef = useRef<HTMLElement>(null);
  const {headingRef, uploadButtonRef, fileInputRef, searchRef, binLinkRef} =
    refs;
  const [search, setSearch] = useState('');
  const dialogs = useTemplateDialogs(!isShown);
  const isCovered = !isShown || dialogs.fingerprinted !== undefined;
  const {list, templates, answer, isSettled, reload} = useServerList({
    queryKey: templateListKey,
    load: listTemplates,
    isCovered,
  });
  useFocusFromBin(binVisits, binLinkRef);
  // Focus goes back once the form is gone and the list is here.
  useReturnedFocus({isShown, isSettled}, returnedFrom, headingRef);
  useKeptFocus(answer, isCovered, headingRef);
  const cache = useTemplateCache();
  const {result, clear, upload, deleting, handlers, pending} =
    useGalleryActions(refs, cache, () => setSearch(''));
  useForgetBehindBin(isBehindBin, clear);
  const takesDrops =
    !isCovered && list.status === 'ready' && upload.fileName === undefined;
  const invitesDrop = useFileDrop(takesDrops, upload.start);
  const matches = searchTemplates(templates, search);

  return (
    <main ref={pageRef} className={styles.page} {...keepsFocusThroughSeries}>
      <GalleryToolbar headingRef={headingRef} binLinkRef={binLinkRef}>
        <UploadButton
          ref={uploadButtonRef}
          inputRef={fileInputRef}
          disabled={list.status !== 'ready'}
          busy={upload.fileName !== undefined}
          onOpen={refs.chooseFile}
          onChoose={upload.start}
        />
        {templates.length > 0 && (
          <TemplateSearch ref={searchRef} value={search} onChange={setSearch} />
        )}
      </GalleryToolbar>
      <GalleryMessages
        uploadingFile={upload.fileName}
        refs={refs}
        result={result}
        pending={pending}
        onClear={clear}
        {...handlers}
      />
      <TemplateCount
        shown={matches.length}
        total={templates.length}
        isSearching={search.trim() !== ''}
      />
      <TemplateCollection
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
        marked={{id: markedId(result), ref: refs.markedCardRef}}
        deleting={deleting}
        onDelete={handlers.onDelete}
        onShowFingerprint={dialogs.showFingerprint}
      />
      {invitesDrop && <DropOverlay />}
      <TemplateDialogs {...dialogs} />
      {/* Last, so that the message is on the page when the cards move. */}
      <CardMovement
        result={result}
        pageRef={pageRef}
        messageRef={refs.resultRef}
      />
    </main>
  );
}
