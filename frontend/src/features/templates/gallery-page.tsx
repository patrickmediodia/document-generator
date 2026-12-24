import {Caption1, makeStyles, tokens} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

import {DeleteDialog} from './delete-dialog';
import {DropOverlay} from './drop-overlay';
import {GalleryToolbar} from './gallery-toolbar';
import {ResultBar} from './result-bar';
import {countTemplates} from './search-templates';
import {TemplateCollection} from './template-collection';
import {TemplateSearch} from './template-search';
import {UploadButton} from './upload-button';
import {UploadProgress} from './upload-progress';
import {useGallery, useGalleryRefs} from './use-gallery';

const useStyles = makeStyles({
  page: {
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
  count: {color: tokens.colorNeutralForeground3},
});

export function GalleryPage(): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const {headingRef, uploadButtonRef, fileInputRef, searchRef, resultRef} =
    refs;
  const gallery = useGallery(refs);
  const {list, templates, matches, search, result, doomed} = gallery;
  const hasTemplates = templates.length > 0;

  return (
    <main className={styles.page}>
      <GalleryToolbar headingRef={headingRef}>
        <UploadButton
          ref={uploadButtonRef}
          inputRef={fileInputRef}
          disabled={list.status !== 'ready'}
          busy={gallery.uploading !== undefined}
          onOpen={gallery.chooseFile}
          onChoose={gallery.upload}
        />
        {hasTemplates && (
          <TemplateSearch
            ref={searchRef}
            value={search}
            onChange={gallery.setSearch}
          />
        )}
      </GalleryToolbar>
      {gallery.uploading !== undefined && (
        <UploadProgress fileName={gallery.uploading} />
      )}
      {result && (
        <ResultBar
          // A new element for every message, so that each one is announced.
          key={result.id}
          ref={resultRef}
          result={result.message}
          onDismiss={gallery.dismiss}
          onRecover={gallery.recover}
          onShowAll={gallery.focusResult}
        />
      )}
      {/* Stays on the page, so that a changed count is announced. */}
      <Caption1 role="status" className={styles.count}>
        {hasTemplates &&
          countTemplates(matches.length, templates.length, search)}
      </Caption1>
      <TemplateCollection
        list={list}
        matches={matches}
        search={search}
        onClearSearch={gallery.clearSearch}
        onRetry={gallery.retryList}
        onDelete={gallery.askToDelete}
      />
      {gallery.invitesDrop && <DropOverlay />}
      {doomed && (
        <DeleteDialog
          template={doomed}
          onCancel={gallery.cancelDelete}
          onDeleted={() => gallery.finishDelete(doomed)}
        />
      )}
    </main>
  );
}
