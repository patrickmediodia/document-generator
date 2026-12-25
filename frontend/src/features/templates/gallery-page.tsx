import {makeStyles, tokens} from '@fluentui/react-components';
import {useState} from 'react';
import type {ReactElement} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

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
import {useReturnedFocus} from './focus-returned-card';
import {useGalleryRefs} from './use-gallery-refs';
import {useRefreshOnReturn} from './gallery/use-refresh-on-return';
import {useFileDrop} from './upload/use-file-drop';
import {useResult} from './results/use-result';
import {useTemplateDialogs} from './use-template-dialogs';
import {useShowStored} from './results/use-show-stored';
import {useTemplateList} from './gallery/use-template-list';
import {useUpload} from './upload/use-upload';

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

interface GalleryPageProps {
  /** False while a form covers the gallery. */
  isShown: boolean;
  /** A new number each time the address leaves a form. */
  visit: number;
  /** The templates whose forms have answers that are not downloaded. */
  unfinished: ReadonlySet<string>;
  /** The template whose form the person has just left. */
  returnedFrom: string | undefined;
  /** Told of every template that is no longer in the library. */
  onRemoved: (templateId: string) => void;
}

export function GalleryPage({
  isShown,
  visit,
  unfinished,
  returnedFrom,
  onRemoved,
}: GalleryPageProps): ReactElement {
  const styles = useStyles();
  const refs = useGalleryRefs();
  const {headingRef, uploadButtonRef, fileInputRef, searchRef} = refs;
  const templateList = useTemplateList({
    visit,
    onRemoved,
  });
  const {list, templates, loadedVisit, reload, add, remove} = templateList;
  // Focus goes back once the form is gone and the list is here.
  useReturnedFocus(isShown && loadedVisit === visit, returnedFrom, headingRef);
  const {result, show, replace, clear} = useResult();
  const [search, setSearch] = useState('');
  const dialogs = useTemplateDialogs((template) => {
    remove(template.id);
    show({kind: 'deleted', name: template.name});
    // After the dialog has let go of focus.
    requestAnimationFrame(() => headingRef.current?.focus());
  });
  useRefreshOnReturn(templateList, !isShown || dialogs.isOpen, headingRef);
  const upload = useUpload({
    refs,
    onStart: clear,
    onFinish(message, added) {
      if (added) {
        add(added);
        setSearch('');
      }
      show(message);
    },
  });
  const showStored = useShowStored({
    refs,
    result,
    onReveal: () => setSearch(''),
    remove,
    replace,
  });
  const takesDrops =
    isShown &&
    list.status === 'ready' &&
    !dialogs.isOpen &&
    upload.fileName === undefined;
  const invitesDrop = useFileDrop(takesDrops, upload.start);
  const matches = searchTemplates(templates, search);

  return (
    <main className={styles.page}>
      <GalleryToolbar headingRef={headingRef}>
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
        onClear={clear}
        onChooseFile={refs.chooseFile}
        onUpload={upload.retry}
        onShowTemplate={showStored}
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
        unfinished={unfinished}
        marked={{id: markedId(result), ref: refs.markedCardRef}}
        {...dialogs.cardActions}
      />
      {invitesDrop && <DropOverlay />}
      <TemplateDialogs {...dialogs} isShown={isShown} unfinished={unfinished} />
    </main>
  );
}
