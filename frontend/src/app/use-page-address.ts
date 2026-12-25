/* Follows the address, which says what to show, and takes a form's away. */
import {useEffect, useRef, useState} from 'react';

import {galleryAddress, templateIdIn} from '@/lib/addresses';

interface Page {
  /** The template whose form is asked for. Without one, only the gallery is. */
  openId: string | undefined;
  /** The template whose form was last open before this address. */
  leftId: string | undefined;
  /**
   * A new number each time the address leaves a form, so that the gallery can
   * bring its list up to date.
   */
  galleryVisit: number;
}

/** What the app notes about one of its own history entries. */
interface EntryNote {
  /** Whether the entry before this one is the gallery's. */
  followsGallery: boolean;
}

/** Notes a new entry. One that already has a note is being visited again. */
function noteEntry(note: EntryNote) {
  const noted: unknown = window.history.state;
  if (noted === null || noted === undefined) {
    window.history.replaceState(note, '');
  }
}

function followsGallery(): boolean {
  const note: unknown = window.history.state;
  return (
    typeof note === 'object' &&
    note !== null &&
    'followsGallery' in note &&
    note.followsGallery === true
  );
}

/** The page at the present address, after the one that was on screen. */
function nextPage(before?: Page): Page {
  const openId = templateIdIn(window.location.hash);
  const {openId: formBefore, leftId, galleryVisit = 1} = before ?? {};
  const closes = openId === undefined && formBefore !== undefined;
  return {
    openId,
    leftId: formBefore ?? leftId,
    galleryVisit: galleryVisit + Number(closes),
  };
}

export function usePageAddress(): Page & {
  /** Takes the form's address away. Asking again meanwhile does nothing. */
  close: () => void;
} {
  const [page, setPage] = useState(() => nextPage());
  const isClosingRef = useRef(false);

  useEffect(() => {
    let previous = window.location.hash;
    noteEntry({followsGallery: false});

    function follow() {
      noteEntry({followsGallery: templateIdIn(previous) === undefined});
      previous = window.location.hash;
      isClosingRef.current = false;
      setPage(nextPage);
    }

    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);

  function close() {
    // Going back takes a while, and a second step back would leave the gallery.
    if (
      isClosingRef.current ||
      templateIdIn(window.location.hash) === undefined
    ) {
      return;
    }
    isClosingRef.current = true;
    if (followsGallery()) {
      window.history.back();
    } else {
      window.location.replace(galleryAddress);
    }
  }

  return {...page, close};
}
