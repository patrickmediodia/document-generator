/* What happens on the gallery page, and where focus goes when it does. */
import {useRef, useState} from 'react';
import type {RefObject} from 'react';

import type {Recovery, ResultMessage} from './result-message';
import {searchTemplates} from './search-templates';
import type {TemplateSummary} from './template-answers';
import {useFileDrop} from './use-file-drop';
import {useResult} from './use-result';
import {useTemplateList} from './use-template-list';
import type {TemplateList} from './use-template-list';
import {useUpload} from './use-upload';

export interface GalleryRefs {
  headingRef: RefObject<HTMLHeadingElement | null>;
  uploadButtonRef: RefObject<HTMLButtonElement | null>;
  fileInputRef: RefObject<HTMLInputElement | null>;
  searchRef: RefObject<HTMLInputElement | null>;
  resultRef: RefObject<HTMLDivElement | null>;
}

export function useGalleryRefs(): GalleryRefs {
  return {
    headingRef: useRef<HTMLHeadingElement>(null),
    uploadButtonRef: useRef<HTMLButtonElement>(null),
    fileInputRef: useRef<HTMLInputElement>(null),
    searchRef: useRef<HTMLInputElement>(null),
    resultRef: useRef<HTMLDivElement>(null),
  };
}

/** Moves focus to the fallback if the focused control left the page. */
function rescueFocus(fallback: RefObject<HTMLElement | null>) {
  requestAnimationFrame(() => {
    if (document.activeElement === document.body) {
      fallback.current?.focus();
    }
  });
}

interface Gallery {
  list: TemplateList;
  templates: TemplateSummary[];
  /** The templates that match the search. */
  matches: TemplateSummary[];
  search: string;
  setSearch: (search: string) => void;
  result: {id: number; message: ResultMessage} | undefined;
  uploading: string | undefined;
  invitesDrop: boolean;
  /** The template that the dialog asks about. */
  doomed: TemplateSummary | undefined;
  retryList: () => void;
  clearSearch: () => void;
  chooseFile: () => void;
  upload: (files: File[]) => void;
  recover: (recovery: Recovery) => void;
  dismiss: () => void;
  focusResult: () => void;
  askToDelete: (template: TemplateSummary) => void;
  cancelDelete: () => void;
  finishDelete: (template: TemplateSummary) => void;
}

export function useGallery(refs: GalleryRefs): Gallery {
  const {list, reload, addFirst, remove} = useTemplateList();
  const {result, show, clear} = useResult();
  const [search, setSearch] = useState('');
  const [doomed, setDoomed] = useState<TemplateSummary>();

  const uploader = useUpload({
    onStart() {
      // The message goes away, so focus cannot stay in it.
      if (refs.resultRef.current?.contains(document.activeElement) === true) {
        refs.uploadButtonRef.current?.focus();
      }
      clear();
      // The result will show at the top of the page.
      window.scrollTo({top: 0});
    },
    onFinish(message, added) {
      if (added) {
        addFirst(added);
        setSearch('');
        rescueFocus(refs.searchRef);
      }
      show(message);
    },
  });
  const invitesDrop = useFileDrop(
    list.status === 'ready' && uploader.fileName === undefined && !doomed,
    uploader.start,
  );

  const templates = list.status === 'ready' ? list.templates : [];

  function chooseFile() {
    refs.fileInputRef.current?.click();
  }

  function retryList() {
    refs.headingRef.current?.focus();
    reload();
  }

  return {
    list,
    templates,
    matches: searchTemplates(templates, search),
    search,
    setSearch,
    result,
    uploading: uploader.fileName,
    invitesDrop,
    doomed,
    retryList,
    chooseFile,
    upload: uploader.start,
    clearSearch() {
      setSearch('');
      refs.searchRef.current?.focus();
    },
    recover(recovery) {
      if (recovery.action === 'choose') {
        chooseFile();
      } else if (recovery.action === 'retry') {
        refs.headingRef.current?.focus();
        uploader.retry(recovery.upload);
      } else {
        clear();
        retryList();
      }
    },
    dismiss() {
      refs.uploadButtonRef.current?.focus();
      clear();
    },
    focusResult() {
      refs.resultRef.current?.focus();
    },
    askToDelete: setDoomed,
    cancelDelete() {
      setDoomed(undefined);
    },
    finishDelete(template) {
      remove(template.id);
      setDoomed(undefined);
      show({kind: 'deleted', name: template.name});
      // After the dialog has let go of focus.
      requestAnimationFrame(() => refs.headingRef.current?.focus());
    },
  };
}
