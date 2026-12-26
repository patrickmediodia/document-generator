/* Makes the browser ask before closing or reloading would lose answers. */
import {useEffect, useEffectEvent} from 'react';

export function useLeaveWarning(
  isFormOpen: boolean,
  hasSomethingToLose: () => boolean,
): void {
  const ask = useEffectEvent((event: BeforeUnloadEvent) => {
    if (hasSomethingToLose()) {
      event.preventDefault();
    }
  });

  useEffect(() => {
    if (!isFormOpen) {
      return undefined;
    }
    function listen(event: BeforeUnloadEvent) {
      ask(event);
    }
    window.addEventListener('beforeunload', listen);
    return () => window.removeEventListener('beforeunload', listen);
  }, [isFormOpen]);
}
