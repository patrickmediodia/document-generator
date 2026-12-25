/*
 * Follows the address, which says what to show, and holds a move away from a
 * form while there is something to lose.
 */
import {useEffect, useEffectEvent, useRef, useState} from 'react';

import {galleryAddress, templateAddress, templateIdIn} from '@/lib/addresses';

import {createHistoryEntries} from './history-entries';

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

interface PageAddress extends Page {
  /** Whether a move away from the form waits for an answer. */
  isAsking: boolean;
  /** Takes the form's address away. Asking again meanwhile does nothing. */
  close: () => void;
  /** Goes back to the form's address. */
  stay: () => void;
  /** Lets the move that waits happen. */
  leave: () => void;
}

/** The page at an address, after the one that was on screen. */
function nextPage(address: string, before?: Page): Page {
  const openId = templateIdIn(address);
  const {openId: formBefore, leftId, galleryVisit = 1} = before ?? {};
  const closes = openId === undefined && formBefore !== undefined;
  return {
    openId,
    leftId: formBefore ?? leftId,
    galleryVisit: galleryVisit + Number(closes),
  };
}

/** Whether the present address takes a form away. */
function leaves(shown: string | undefined) {
  return shown !== undefined && templateIdIn(window.location.hash) !== shown;
}

export function usePageAddress(hasSomethingToLose: boolean): PageAddress {
  const [page, setPage] = useState(() => nextPage(window.location.hash));
  const [isAsking, setIsAsking] = useState(false);
  const [entries] = useState(createHistoryEntries);
  // Read by listeners, which can run again before the page is drawn anew.
  const shownRef = useRef(page.openId);
  const formEntryRef = useRef(0);
  /** A move that the app itself has started, which nothing is asked about. */
  const moveRef = useRef<'closing' | 'returning'>(undefined);

  /** Shows what the present address asks for. */
  function show() {
    const address = window.location.hash;
    moveRef.current = undefined;
    shownRef.current = templateIdIn(address);
    formEntryRef.current = entries.present();
    setPage((before) => nextPage(address, before));
  }

  /** Gives the present entry another address. */
  function write(address: string) {
    entries.write(address);
    formEntryRef.current = entries.present();
  }

  /** Ends the way back to a form, wherever it has led. */
  function arrive(shown: string) {
    moveRef.current = undefined;
    if (templateIdIn(window.location.hash) === shown) {
      formEntryRef.current = entries.present();
    } else {
      write(templateAddress(shown));
    }
  }

  const follow = useEffectEvent(() => {
    const isNewAddress = entries.note();
    // The same address loaded again asks for nothing.
    if (!isNewAddress && moveRef.current === undefined) {
      return;
    }
    const shown = shownRef.current;
    if (moveRef.current === 'returning' && shown !== undefined) {
      arrive(shown);
      return;
    }
    const isHeld =
      moveRef.current !== 'closing' && leaves(shown) && hasSomethingToLose;
    setIsAsking(isHeld);
    if (!isHeld) {
      show();
    }
  });

  useEffect(() => {
    entries.note();
    formEntryRef.current = entries.present();

    function listen() {
      follow();
    }

    window.addEventListener('popstate', listen);
    return () => window.removeEventListener('popstate', listen);
  }, [entries]);

  function takeAway() {
    if (entries.followsGallery()) {
      moveRef.current = 'closing';
      window.history.back();
    } else {
      write(galleryAddress);
      show();
    }
  }

  return {
    ...page,
    isAsking,
    close() {
      // Going back takes a while, and a second step would leave the gallery.
      if (
        moveRef.current !== undefined ||
        templateIdIn(window.location.hash) === undefined
      ) {
        return;
      }
      if (hasSomethingToLose) {
        setIsAsking(true);
      } else {
        takeAway();
      }
    },
    stay() {
      setIsAsking(false);
      const shown = shownRef.current;
      if (shown === undefined || templateIdIn(window.location.hash) === shown) {
        return;
      }
      if (entries.goTo(formEntryRef.current)) {
        moveRef.current = 'returning';
      } else {
        write(templateAddress(shown));
      }
    },
    leave() {
      setIsAsking(false);
      if (templateIdIn(window.location.hash) === shownRef.current) {
        takeAway();
      } else {
        show();
      }
    },
  };
}
