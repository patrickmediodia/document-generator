import {makeStyles, tokens} from '@fluentui/react-components';
import {useState} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

import {DeleteDialog} from './delete-dialog';
import {DropOverlay} from './drop-overlay';
import {GalleryToolbar} from './gallery-toolbar';
import {ResultBar} from './result-bar';
import {searchTemplates} from './search-templates';
import {TemplateCollection} from './template-collection';
import {TemplateCount} from './template-count';
import {TemplateSearch} from './template-search';
import {UploadButton} from './upload-button';
import {UploadProgress} from './upload-progress';
import {useGalleryRefs} from './use-gallery-refs';
import {useDeleteDialog} from './use-delete-dialog';
import {useFileDrop} from './use-file-drop';
import {useResult} from './use-result';
import {useTemplateList} from './use-template-list';
import {useUpload} from './use-upload';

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
});

/** Files can be dropped once the templates are listed and nothing else runs. */
function canTakeDrops(gallery: {
  isListed: boolean;
  isDeleting: boolean;
  isUploading: boolean;
}): boolean {
  return gallery.isListed && !gallery.isDeleting && !gallery.isUploading;
}

export function GalleryPage(): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const {headingRef, uploadButtonRef, fileInputRef, searchRef} = refs;
  const {list, reload, addFirst, remove} = useTemplateList();
  const {result, show, clear} = useResult();
  const [search, setSearch] = useState('');
  const deletion = useDeleteDialog((template) => {
    remove(template.id);
    show({kind: 'deleted', name: template.name});
    // After the dialog has let go of focus.
    requestAnimationFrame(() => headingRef.current?.focus());
  });
  const upload = useUpload({
    refs,
    onStart: clear,
    onFinish(message, added) {
      if (added) {
        addFirst(added);
        setSearch('');
      }
      show(message);
    },
  });
  const takesDrops = canTakeDrops({
    isListed: list.status === 'ready',
    isDeleting: deletion.doomed !== undefined,
    isUploading: upload.fileName !== undefined,
  });
  const invitesDrop = useFileDrop(takesDrops, upload.start);
  const templates = list.status === 'ready' ? list.templates : [];
  const matches = searchTemplates(templates, search);

  function chooseFile() {
    fileInputRef.current?.click();
  }

  function retryList() {
    headingRef.current?.focus();
    reload();
  }

  function refreshList() {
    // A search could hide the template that may have been saved.
    setSearch('');
    retryList();
  }

  return (
    <main className={styles.page}>
      <GalleryToolbar headingRef={headingRef}>
        <UploadButton
          ref={uploadButtonRef}
          inputRef={fileInputRef}
          disabled={list.status !== 'ready'}
          busy={upload.fileName !== undefined}
          onOpen={chooseFile}
          onChoose={upload.start}
        />
        {templates.length > 0 && (
          <TemplateSearch ref={searchRef} value={search} onChange={setSearch} />
        )}
      </GalleryToolbar>
      {upload.fileName !== undefined && (
        <UploadProgress fileName={upload.fileName} />
      )}
      {result && (
        <ResultBar
          // A new element for every message, so that each one is announced.
          key={result.id}
          refs={refs}
          message={result.message}
          onClear={clear}
          onChooseFile={chooseFile}
          onRetryUpload={upload.retry}
          onRefreshList={refreshList}
        />
      )}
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
        onRetry={retryList}
        onDelete={deletion.ask}
      />
      {invitesDrop && <DropOverlay />}
      {deletion.doomed && (
        <DeleteDialog
          template={deletion.doomed}
          onCancel={deletion.cancel}
          onDeleted={deletion.finish}
        />
      )}
    </main>
  );
}
