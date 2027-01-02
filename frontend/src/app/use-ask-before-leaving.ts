/* Has the browser ask before the page is left. */
import {useEffect} from 'react';

export function useAskBeforeLeaving(asks: boolean): void {
  useEffect(() => {
    if (!asks) {
      return undefined;
    }
    function ask(event: BeforeUnloadEvent) {
      event.preventDefault();
    }
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, [asks]);
}
