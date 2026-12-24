import {makeStyles, tokens} from '@fluentui/react-components';
import {useState} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

import {DeleteDialog} from './delete-dialog';
import {DropOverlay} from './drop-overlay';
import {GalleryToolbar} from './gallery-toolbar';
import {PageResult} from './page-result';
import {searchTemplates} from './search-templates';
import {TemplateCollection} from './template-collection';
import {TemplateCount} from './template-count';
import {TemplateSearch} from './template-search';
import {UploadButton} from './upload-button';
import {UploadProgress} from './upload-progress';
import {useGalleryRefs} from './use-gallery-refs';
import {usePageDelete} from './use-page-delete';
import {usePageUpload} from './use-page-upload';
import {useResult} from './use-result';
import {useTemplateList} from './use-template-list';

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

export function GalleryPage(): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const {headingRef, uploadButtonRef, fileInputRef, searchRef} = refs;
  const {list, reload, addFirst, remove} = useTemplateList();
  const {result, show, clear} = useResult();
  const [search, setSearch] = useState('');
  const deletion = usePageDelete((template) => {
    remove(template.id);
    show({kind: 'deleted', name: template.name});
    // After the dialog has let go of focus.
    requestAnimationFrame(() => headingRef.current?.focus());
  });
  const upload = usePageUpload({
    refs,
    takesDrops: list.status === 'ready' && !deletion.doomed,
    onStart: clear,
    onFinish(message, added) {
      if (added) {
        addFirst(added);
        setSearch('');
      }
      show(message);
    },
  });
  const templates = list.status === 'ready' ? list.templates : [];
  const matches = searchTemplates(templates, search);

  function chooseFile() {
    fileInputRef.current?.click();
  }

  function retryList() {
    headingRef.current?.focus();
    reload();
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
        <PageResult
          // A new element for every message, so that each one is announced.
          key={result.id}
          refs={refs}
          message={result.message}
          onClear={clear}
          onChooseFile={chooseFile}
          onRetryUpload={upload.retry}
          onRefreshList={retryList}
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
      {upload.invitesDrop && <DropOverlay />}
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
