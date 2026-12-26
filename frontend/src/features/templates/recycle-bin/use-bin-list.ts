/* Loads what is in the recycle bin, and keeps the list up to date. */
import {useCallback, useEffect, useRef, useState} from 'react';

import {listDeleted} from './bin-api';
import type {DeletedTemplate} from './bin-api';

export type BinList =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'ready'; templates: DeletedTemplate[]};

interface BinListControl {
  list: BinList;
  /** How many requests for the list have been answered. */
  answers: number;
  reload: () => void;
  /** Asks for the list again, and keeps the rows until it arrives. */
  refresh: () => void;
  remove: (templateId: string) => void;
}

export function useBinList(): BinListControl {
  const [list, setList] = useState<BinList>({status: 'loading'});
  const [attempt, setAttempt] = useState(0);
  const [answers, setAnswers] = useState(0);
  const isAskingRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      isAskingRef.current = true;
      const result = await listDeleted(controller.signal);
      if (result.kind === 'cancelled') {
        return;
      }
      isAskingRef.current = false;
      setAnswers((count) => count + 1);
      if (result.kind === 'ok') {
        setList({status: 'ready', templates: result.data});
        return;
      }
      const reason = result.kind === 'refused' ? result.message : undefined;
      // Rows on screen are worth more than the news that asking failed.
      setList((current) =>
        current.status === 'ready' ? current : {status: 'failed', reason},
      );
    }

    void load();
    return () => controller.abort();
  }, [attempt]);

  const refresh = useCallback(() => setAttempt((count) => count + 1), []);

  return {
    list,
    answers,
    reload() {
      setList({status: 'loading'});
      refresh();
    },
    refresh,
    remove(templateId) {
      setList((current) =>
        current.status === 'ready'
          ? {
              status: 'ready',
              templates: current.templates.filter(({id}) => id !== templateId),
            }
          : current,
      );
      // A list asked for before the removal would bring it back.
      if (isAskingRef.current) {
        refresh();
      }
    },
  };
}
