/* Remembers which date fields hold only part of a date. */
import {useCallback} from 'react';

import {useCurrentState} from '../use-current-state';

const none: ReadonlySet<string> = new Set();

interface UnfinishedDates {
  ids: ReadonlySet<string>;
  /** The same at this moment, also before it is drawn. */
  read: () => ReadonlySet<string>;
  note: (fieldId: string, isUnfinished: boolean) => void;
  forgetAll: () => void;
}

export function useUnfinishedDates(): UnfinishedDates {
  const [ids, change, read] = useCurrentState(none);

  const note = useCallback(
    (fieldId: string, isUnfinished: boolean) => {
      change((current) => {
        if (current.has(fieldId) === isUnfinished) {
          return current;
        }
        const next = new Set(current);
        if (isUnfinished) {
          next.add(fieldId);
        } else {
          next.delete(fieldId);
        }
        return next;
      });
    },
    [change],
  );

  return {ids, read, note, forgetAll: () => change(() => none)};
}
