/* Remembers which date fields hold only part of a date. */
import {useCallback, useState} from 'react';

interface UnfinishedDates {
  ids: ReadonlySet<string>;
  note: (fieldId: string, isUnfinished: boolean) => void;
  forgetAll: () => void;
}

export function useUnfinishedDates(): UnfinishedDates {
  const [ids, setIds] = useState<ReadonlySet<string>>(() => new Set());

  const note = useCallback((fieldId: string, isUnfinished: boolean) => {
    setIds((current) => {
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
  }, []);

  return {ids, note, forgetAll: () => setIds(new Set())};
}
