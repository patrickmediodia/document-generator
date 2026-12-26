/* Makes the browser ask before closing or reloading would lose answers. */
import {useEffect} from 'react';

function ask(event: BeforeUnloadEvent) {
  event.preventDefault();
}

export function useLeaveWarning(hasSomethingToLose: boolean): void {
  useEffect(() => {
    if (!hasSomethingToLose) {
      return undefined;
    }
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, [hasSomethingToLose]);
}
