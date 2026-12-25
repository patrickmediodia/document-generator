/* Follows the address, which says what page to show. */
import {useEffect, useState} from 'react';

import {templateIdIn} from '@/lib/addresses';

interface Page {
  /** The template whose form is asked for. Without one, the gallery is. */
  openId: string | undefined;
  /** The template whose form was last open before this address. */
  leftId: string | undefined;
}

export function usePageAddress(): Page {
  const [page, setPage] = useState<Page>(() => ({
    openId: templateIdIn(window.location.hash),
    leftId: undefined,
  }));

  useEffect(() => {
    function follow() {
      setPage(({openId, leftId}) => ({
        openId: templateIdIn(window.location.hash),
        leftId: openId ?? leftId,
      }));
    }

    window.addEventListener('hashchange', follow);
    return () => window.removeEventListener('hashchange', follow);
  }, []);

  return page;
}
