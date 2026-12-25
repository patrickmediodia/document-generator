import {useRef} from 'react';
import type {RefObject} from 'react';

/** The controls that the gallery moves focus to, or opens. */
export interface GalleryRefs {
  headingRef: RefObject<HTMLHeadingElement | null>;
  uploadButtonRef: RefObject<HTMLButtonElement | null>;
  fileInputRef: RefObject<HTMLInputElement | null>;
  searchRef: RefObject<HTMLInputElement | null>;
  resultRef: RefObject<HTMLDivElement | null>;
  markedCardRef: RefObject<HTMLHeadingElement | null>;
}

export function useGalleryRefs(): GalleryRefs {
  return {
    headingRef: useRef<HTMLHeadingElement>(null),
    uploadButtonRef: useRef<HTMLButtonElement>(null),
    fileInputRef: useRef<HTMLInputElement>(null),
    searchRef: useRef<HTMLInputElement>(null),
    resultRef: useRef<HTMLDivElement>(null),
    markedCardRef: useRef<HTMLHeadingElement>(null),
  };
}
