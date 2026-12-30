/* The gallery's controls that focus moves to. */
import {useRef} from 'react';
import type {RefObject} from 'react';

/** The controls that the gallery moves focus to, or opens. */
export interface GalleryRefs {
  headingRef: RefObject<HTMLHeadingElement | null>;
  uploadButtonRef: RefObject<HTMLButtonElement | null>;
  moreButtonRef: RefObject<HTMLButtonElement | null>;
  fileInputRef: RefObject<HTMLInputElement | null>;
  searchRef: RefObject<HTMLInputElement | null>;
  resultRef: RefObject<HTMLDivElement | null>;
  markedCardRef: RefObject<HTMLHeadingElement | null>;
  /** Opens the file picker. */
  chooseFile: () => void;
}

export function useGalleryRefs(): GalleryRefs {
  const fileInputRef = useRef<HTMLInputElement>(null);
  return {
    headingRef: useRef<HTMLHeadingElement>(null),
    uploadButtonRef: useRef<HTMLButtonElement>(null),
    moreButtonRef: useRef<HTMLButtonElement>(null),
    fileInputRef,
    searchRef: useRef<HTMLInputElement>(null),
    resultRef: useRef<HTMLDivElement>(null),
    markedCardRef: useRef<HTMLHeadingElement>(null),
    chooseFile: () => fileInputRef.current?.click(),
  };
}
