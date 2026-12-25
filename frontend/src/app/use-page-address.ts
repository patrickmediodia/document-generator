/* Follows the address, which says what page to show. */
import {useEffect, useState} from 'react';

import {templateIdIn} from '@/lib/addresses';

interface Page {
  /** The template whose form is asked for. Without one, the gallery is. */
  openId: string | undefined;
  /** The template whose form was last open before this address. */
  leftId: string | undefined;
  /**
   * How often the gallery has come on screen. Zero until it first does, and a
   * new number each time, so that it can bring its list up to date.
   */
  galleryVisit: number;
}

/** The page at the present address, after the one that was on screen. */
function nextPage(before?: Page): Page {
  const openId = templateIdIn(window.location.hash);
  const {openId: formBefore, leftId, galleryVisit = 0} = before ?? {};
  const arrives = openId === undefined && (!before || formBefore !== undefined);
  return {
    openId,
    leftId: formBefore ?? leftId,
    galleryVisit: galleryVisit + Number(arrives),
  };
}

export function usePageAddress(): Page {
  const [page, setPage] = useState(() => nextPage());

  useEffect(() => {
    function follow() {
      setPage(nextPage);
    }

    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);

  return page;
}
