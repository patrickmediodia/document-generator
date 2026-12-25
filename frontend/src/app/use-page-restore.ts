/*
 * Tells when the browser brings the whole page back as it was left, with
 * everything in it.
 */
import {useEffect, useEffectEvent} from 'react';

export function usePageRestore(onRestore: () => void): void {
  const restore = useEffectEvent(onRestore);

  useEffect(() => {
    function follow(event: PageTransitionEvent) {
      if (event.persisted) {
        restore();
      }
    }

    window.addEventListener('pageshow', follow);
    return () => window.removeEventListener('pageshow', follow);
  }, []);
}
